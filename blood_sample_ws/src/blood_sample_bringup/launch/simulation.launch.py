"""Launch file to bring up the blood sample sorting simulation.

Launches:
  - Robot description (custom UR5 + gripper URDF)
  - Gazebo with the lab environment world
  - gz_ros2_control (controller_manager is created by the Gazebo plugin)
  - joint_state_broadcaster, joint_trajectory_controller, gripper_controller
  - ros_gz_bridge for camera and clock
  - MoveIt 2 for motion planning
"""
import os
import yaml

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    RegisterEventHandler,
    SetEnvironmentVariable,
    TimerAction,
)
from launch.event_handlers import OnProcessExit
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
from ament_index_python.packages import get_package_share_directory


def load_yaml(package_name, file_path):
    package_path = get_package_share_directory(package_name)
    absolute_file_path = os.path.join(package_path, file_path)
    with open(absolute_file_path) as f:
        return yaml.safe_load(f)


def generate_launch_description():
    # Paths
    bringup_share = get_package_share_directory('blood_sample_bringup')
    world_file = os.path.join(bringup_share, 'worlds', 'lab_environment.sdf')

    # Launch arguments
    use_sim_time_arg = DeclareLaunchArgument(
        'use_sim_time', default_value='true',
        description='Use simulation (Gazebo) clock'
    )

    # Set IGN_GAZEBO_RESOURCE_PATH so Gazebo can find UR meshes
    ur_description_share = get_package_share_directory('ur_description')
    gz_resource_path = SetEnvironmentVariable(
        name='IGN_GAZEBO_RESOURCE_PATH',
        value=os.path.dirname(ur_description_share)
        + ':' + os.path.join(ur_description_share, 'meshes')
        + ':' + os.path.dirname(bringup_share),
    )

    # Set IGN_GAZEBO_SYSTEM_PLUGIN_PATH so Gazebo can find ign_ros2_control
    gz_plugin_path = SetEnvironmentVariable(
        name='IGN_GAZEBO_SYSTEM_PLUGIN_PATH',
        value='/opt/ros/humble/lib',
    )

    # ---- Robot Description ----
    robot_description_content = Command([
        PathJoinSubstitution([FindExecutable(name='xacro')]),
        ' ',
        os.path.join(bringup_share, 'urdf', 'ur5_blood_sample.urdf.xacro'),
        ' ', 'ur_type:=ur5',
        ' ', 'name:=ur',
        ' ', 'force_abs_paths:=true',
    ])

    robot_description = {'robot_description': robot_description_content}

    # Robot state publisher
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[robot_description, {'use_sim_time': True}],
    )

    # ---- Gazebo ----
    gazebo = ExecuteProcess(
        cmd=['ign', 'gazebo', '-r', world_file],
        output='screen',
    )

    # Spawn the robot URDF into Gazebo
    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-name', 'ur5',
            '-topic', 'robot_description',
            '-x', '0.0', '-y', '0.0', '-z', '0.0',
        ],
        output='screen',
    )

    # Bridge: camera + clock. /clock is required because the whole sim stack
    # (controller_manager via ign_ros2_control, RSP, and move_group) runs on
    # sim time; without it move_group can't fetch the current robot state and
    # plans from a stale default -> the arm never reaches targets accurately.
    gz_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock',
            '/scan_camera/image_raw@sensor_msgs/msg/Image@ignition.msgs.Image',
        ],
        output='screen',
    )

    # ---- Controllers (spawned after robot is in Gazebo) ----
    # The controller_manager is created by gz_ros2_control plugin,
    # so we do NOT need a standalone ros2_control_node.

    jsb_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--controller-manager', '/controller_manager'],
        output='screen',
    )

    jtc_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_trajectory_controller', '--controller-manager', '/controller_manager'],
        output='screen',
    )

    gripper_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['gripper_controller', '--controller-manager', '/controller_manager'],
        output='screen',
    )

    # Sequence: spawn_robot exits → JSB → JTC + gripper
    jsb_after_spawn = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=spawn_robot,
            on_exit=[jsb_spawner],
        )
    )
    jtc_after_jsb = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=jsb_spawner,
            on_exit=[jtc_spawner, gripper_spawner],
        )
    )

    # ---- MoveIt 2 ----
    moveit_controllers = load_yaml(
        'blood_sample_bringup', 'config/moveit_controllers.yaml'
    )
    kinematics_yaml = load_yaml('ur_moveit_config', 'config/kinematics.yaml')

    # Humble's ur_moveit_config kinematics.yaml is wrapped in the node-param
    # format (/**: ros__parameters: robot_description_kinematics: <group>: ...).
    # Loaded raw and re-wrapped below, move_group would look for the solver at
    # the wrong depth and bind NO IK solver to the planning group -> OMPL fails
    # with "Unable to construct goal representation". Unwrap to {group: cfg}.
    if '/**' in kinematics_yaml:
        kinematics_yaml = (
            kinematics_yaml['/**']['ros__parameters']
            ['robot_description_kinematics']
        )
    ompl_yaml = load_yaml('ur_moveit_config', 'config/ompl_planning.yaml')
    joint_limits_yaml = load_yaml('ur_moveit_config', 'config/joint_limits.yaml')

    # ur_moveit_config's ompl_planning.yaml only ships planner_configs; it does
    # NOT declare the planning_plugin/request_adapters. Without those the OMPL
    # pipeline never configures and move_group silently falls back to CHOMP,
    # which rejects Cartesian pose goals ("Only joint-space goals are
    # supported"). Inject them so OMPL is actually used.
    ompl_yaml.update({
        'planning_plugin': 'ompl_interface/OMPLPlanner',
        'request_adapters': ' '.join([
            'default_planner_request_adapters/AddTimeOptimalParameterization',
            'default_planner_request_adapters/ResolveConstraintFrames',
            'default_planner_request_adapters/FixWorkspaceBounds',
            'default_planner_request_adapters/FixStartStateBounds',
            'default_planner_request_adapters/FixStartStateCollision',
            'default_planner_request_adapters/FixStartStatePathConstraints',
        ]),
        'start_state_max_bounds_error': 0.1,
    })

    robot_description_kinematics = {
        'robot_description_kinematics': kinematics_yaml
    }

    robot_description_planning = {
        'robot_description_planning': joint_limits_yaml
    }

    robot_description_semantic_content = open(
        os.path.join(bringup_share, 'config', 'ur5_blood_sample.srdf'), 'r'
    ).read()
    robot_description_semantic = {
        'robot_description_semantic': robot_description_semantic_content
    }

    planning_params = {
        'planning_pipelines': ['ompl'],
        'default_planning_pipeline': 'ompl',
    }

    trajectory_execution_params = {
        'trajectory_execution.allowed_start_tolerance': 0.0,
        'trajectory_execution.allowed_execution_duration_scaling': 100.0,
        'trajectory_execution.execution_duration_monitoring': True,
    }

    move_group_node = Node(
        package='moveit_ros_move_group',
        executable='move_group',
        output='screen',
        parameters=[
            robot_description,
            robot_description_semantic,
            robot_description_kinematics,
            robot_description_planning,
            {'ompl': ompl_yaml},
            moveit_controllers,
            planning_params,
            trajectory_execution_params,
            {'use_sim_time': True},
        ],
    )

    # Launch MoveIt AFTER JTC spawner finishes (ensures JTC action server
    # is available when MoveIt's simple_controller_manager creates its
    # action client). The 5s delay allows DDS discovery to complete.
    moveit_after_jtc = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=jtc_spawner,
            on_exit=[TimerAction(period=5.0, actions=[move_group_node])],
        )
    )

    return LaunchDescription([
        use_sim_time_arg,
        gz_resource_path,
        gz_plugin_path,
        # Robot
        robot_state_publisher,
        # Gazebo
        gazebo,
        spawn_robot,
        gz_bridge,
        # Controllers (sequenced)
        jsb_after_spawn,
        jtc_after_jsb,
        # MoveIt (after JTC is active)
        moveit_after_jtc,
    ])
