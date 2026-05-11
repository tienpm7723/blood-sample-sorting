"""Full pipeline launch file.

Launches all nodes for the blood sample sorting system:
  - Simulation launch (UR5 + Gazebo + MoveIt 2 + ros2_control)
  - All processing nodes (tube detector, arm controller, gripper,
    camera, barcode decoder, sorting logic, tray manager)
"""
import os
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    bringup_share = get_package_share_directory('blood_sample_bringup')

    use_sim_time = DeclareLaunchArgument(
        'use_sim_time', default_value='true',
    )

    # 1. Include the simulation launch (robot, controllers, Gazebo, MoveIt)
    simulation_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringup_share, 'launch', 'simulation.launch.py')
        ),
        launch_arguments={'use_sim_time': 'true'}.items(),
    )

    # 2. Processing nodes — launched after a delay to let simulation start
    #    These use wall clock (use_sim_time=False) since they don't need
    #    synchronisation with the physics engine.
    processing_nodes = TimerAction(
        period=8.0,
        actions=[
            # Gripper controller
            Node(
                package='blood_sample_bringup',
                executable='gripper_controller',
                name='gripper_controller',
                output='screen',
            ),
            # Tube detector
            Node(
                package='blood_sample_bringup',
                executable='tube_detector',
                name='tube_detector',
                output='screen',
            ),
            # Arm controller
            Node(
                package='blood_sample_bringup',
                executable='arm_controller',
                name='arm_controller',
                output='screen',
            ),
            # Camera node
            Node(
                package='blood_sample_vision',
                executable='camera_node',
                name='camera_node',
                output='screen',
            ),
            # Barcode decoder
            Node(
                package='blood_sample_vision',
                executable='barcode_decoder',
                name='barcode_decoder',
                output='screen',
            ),
            # Sorting logic
            Node(
                package='blood_sample_sorting',
                executable='sorting_logic',
                name='sorting_logic',
                output='screen',
            ),
            # Tray manager
            Node(
                package='blood_sample_sorting',
                executable='tray_manager',
                name='tray_manager',
                output='screen',
            ),
        ],
    )

    return LaunchDescription([
        use_sim_time,
        simulation_launch,
        processing_nodes,
    ])
