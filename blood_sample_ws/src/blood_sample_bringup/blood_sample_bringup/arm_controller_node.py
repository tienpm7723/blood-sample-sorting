"""Arm controller node.

Controls the UR5 robotic arm for pick-and-place operations using
MoveIt 2 via the MoveGroupInterface action client. Orchestrates
the full cycle: pick tube -> move to scan -> wait for decode -> place.

All movement states are driven by the 2-second state machine tick.
On success, the callback chains to the next movement immediately.
On failure, the callback sets the state back so the tick retries
after a 2-second debounce (no rapid-fire retries).
"""
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.callback_groups import ReentrantCallbackGroup

from action_msgs.msg import GoalStatusArray
from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    Constraints,
    PositionConstraint,
    OrientationConstraint,
    BoundingVolume,
    PlanningScene,
    CollisionObject,
)
from shape_msgs.msg import SolidPrimitive
from geometry_msgs.msg import PoseStamped, Pose
from std_msgs.msg import String
from sensor_msgs.msg import JointState
from rclpy.qos import QoSProfile, DurabilityPolicy
import math
import subprocess


HOME_POSITION = {'x': 0.3, 'y': 0.0, 'z': 0.60}
SCAN_POSITION = {'x': -0.15, 'y': 0.35, 'z': 0.65}
PLANNING_GROUP = 'ur_manipulator'
# Hover clearance: arm stays well above tube tops since grasping is virtual
# (Gazebo set_pose service teleports the tube model). No physical contact
# is needed, so keeping the gripper high prevents knocking neighbors.
APPROACH_HEIGHT = 0.20
TCP_OFFSET = 0.06  # gripper fingertips are 0.06m below tool0
SAFE_GRASP_CLEARANCE = 0.18
SAFE_PLACE_CLEARANCE = 0.18
WORLD_NAME = 'blood_sample_lab'
TUBE_MODELS = [
    ('sample_tube_1', 0.54, -0.06),
    ('sample_tube_2', 0.54, 0.00),
    ('sample_tube_3', 0.54, 0.06),
    ('sample_tube_4', 0.48, -0.06),
]


class ArmControllerNode(Node):
    """Controls UR5 arm for pick-scan-place operations."""

    def __init__(self):
        super().__init__('arm_controller')

        self.cb_group = ReentrantCallbackGroup()

        self.current_joint_state = None
        self.joint_state_sub = self.create_subscription(
            JointState, '/joint_states', self.joint_state_callback, 10
        )

        self.move_group_client = ActionClient(
            self, MoveGroup, 'move_action',
            callback_group=self.cb_group,
        )

        self.tube_pose_sub = self.create_subscription(
            PoseStamped, '/tube_detector/next_tube',
            self.tube_pose_callback, 10,
        )
        self.slot_pose_sub = self.create_subscription(
            PoseStamped, '/tray_manager/slot_pose',
            self.slot_pose_callback, 10,
        )
        self.decode_sub = self.create_subscription(
            String, '/barcode/decoded',
            self.decode_callback, 10,
        )

        # Monitor JTC action status to prevent overlapping trajectories
        self.jtc_executing = False
        self.jtc_status_sub = self.create_subscription(
            GoalStatusArray,
            '/joint_trajectory_controller/follow_joint_trajectory/_action/status',
            self.jtc_status_callback, 10,
        )

        self.tube_request_pub = self.create_publisher(
            String, '/tube_detector/request', 10
        )
        self.camera_trigger_pub = self.create_publisher(
            String, '/camera/trigger', 10
        )
        self.scan_target_pub = self.create_publisher(
            String, '/barcode/scan_target', 10
        )
        self.status_pub = self.create_publisher(
            String, '/arm_controller/status', 10
        )
        self.gripper_pub = self.create_publisher(
            String, '/gripper/command', 10
        )
        self.tube_ack_pub = self.create_publisher(
            String, '/tube_detector/ack', 10
        )
        self.sorting_barcode_pub = self.create_publisher(
            String, '/sorting/barcode', 10
        )
        # Collision objects into MoveIt's planning scene. TRANSIENT_LOCAL so
        # move_group still receives the table even if it subscribes late.
        scene_qos = QoSProfile(
            depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL
        )
        self.planning_scene_pub = self.create_publisher(
            PlanningScene, '/planning_scene', scene_qos
        )

        # State machine
        self.state = 'STARTUP_WAIT'
        self.current_tube_pose = None
        self.current_tube_model = None
        self.current_slot_pose = None
        self.decoded_data = None
        self.move_in_progress = False
        self.startup_ticks = 0
        self.retry_count = 0
        self.max_retries = 5
        self.slot_wait_ticks = 0

        self.state_timer = self.create_timer(2.0, self.state_machine_tick)
        self.get_logger().info('Arm controller started')

    # ---- Subscription callbacks ----

    def joint_state_callback(self, msg):
        self.current_joint_state = msg

    def jtc_status_callback(self, msg):
        self.jtc_executing = any(
            s.status in (1, 2) for s in msg.status_list
        )

    def tube_pose_callback(self, msg):
        self.current_tube_pose = msg
        self.current_tube_model = self._infer_tube_model(msg)
        self.get_logger().info(
            f'Received tube pose: ({msg.pose.position.x:.3f}, '
            f'{msg.pose.position.y:.3f}, {msg.pose.position.z:.3f})'
        )

    def slot_pose_callback(self, msg):
        if self.state not in ('WAITING_FOR_DECODE', 'WAITING_FOR_SLOT'):
            return
        self.current_slot_pose = msg
        self.get_logger().info(
            f'Received slot pose: ({msg.pose.position.x:.3f}, '
            f'{msg.pose.position.y:.3f}, {msg.pose.position.z:.3f})'
        )

    def decode_callback(self, msg):
        if self.state != 'WAITING_FOR_DECODE':
            return
        self.decoded_data = msg.data
        self.get_logger().info(f'Decoded barcode: {msg.data}')

    # ---- Helpers ----

    def publish_status(self, status):
        msg = String()
        msg.data = status
        self.status_pub.publish(msg)

    def set_gripper(self, state):
        msg = String()
        msg.data = state
        self.gripper_pub.publish(msg)
        self.get_logger().info(f'Gripper: {state}')

    def create_pose_goal(self, x, y, z, roll=math.pi, pitch=0.0, yaw=0.0):
        pose = PoseStamped()
        pose.header.frame_id = 'world'
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = x
        pose.pose.position.y = y
        pose.pose.position.z = z

        cy = math.cos(yaw * 0.5)
        sy = math.sin(yaw * 0.5)
        cp = math.cos(pitch * 0.5)
        sp = math.sin(pitch * 0.5)
        cr = math.cos(roll * 0.5)
        sr = math.sin(roll * 0.5)

        pose.pose.orientation.w = cr * cp * cy + sr * sp * sy
        pose.pose.orientation.x = sr * cp * cy - cr * sp * sy
        pose.pose.orientation.y = cr * sp * cy + sr * cp * sy
        pose.pose.orientation.z = cr * cp * sy - sr * sp * cy

        return pose

    def _infer_tube_model(self, pose_msg):
        x = pose_msg.pose.position.x
        y = pose_msg.pose.position.y
        nearest_name = None
        nearest_dist = float('inf')
        for name, model_x, model_y in TUBE_MODELS:
            dist = math.hypot(x - model_x, y - model_y)
            if dist < nearest_dist:
                nearest_name = name
                nearest_dist = dist
        if nearest_dist <= 0.03:
            return nearest_name
        return None

    def _set_model_pose(self, model_name, x, y, z):
        if not model_name:
            return False

        request = (
            f'name: "{model_name}" '
            f'position: {{x: {x:.4f} y: {y:.4f} z: {z:.4f}}} '
            'orientation: {w: 1.0}'
        )
        cmd = [
            'ign', 'service',
            '-s', f'/world/{WORLD_NAME}/set_pose',
            '--reqtype', 'ignition.msgs.Pose',
            '--reptype', 'ignition.msgs.Boolean',
            '--timeout', '2000',
            '--req', request,
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
        except Exception as exc:
            self.get_logger().warn(
                f'Failed to call Gazebo pose service for {model_name}: {exc}'
            )
            return False

        if result.returncode != 0:
            self.get_logger().warn(
                f'Gazebo pose update failed for {model_name}: '
                f'{result.stderr.strip() or result.stdout.strip()}'
            )
            return False

        return True

    def _move_current_tube_to_scan(self):
        return self._set_model_pose(
            self.current_tube_model,
            SCAN_POSITION['x'],
            SCAN_POSITION['y'],
            0.50,
        )

    def _move_current_tube_to_slot(self):
        if self.current_slot_pose is None:
            return False
        return self._set_model_pose(
            self.current_tube_model,
            self.current_slot_pose.pose.position.x,
            self.current_slot_pose.pose.position.y,
            self.current_slot_pose.pose.position.z,
        )

    def build_move_group_goal(self, target_pose):
        goal = MoveGroup.Goal()

        goal.request.group_name = PLANNING_GROUP
        goal.request.num_planning_attempts = 10
        goal.request.allowed_planning_time = 5.0
        goal.request.max_velocity_scaling_factor = 0.3
        goal.request.max_acceleration_scaling_factor = 0.3

        goal.request.workspace_parameters.header.frame_id = 'world'
        goal.request.workspace_parameters.min_corner.x = -1.5
        goal.request.workspace_parameters.min_corner.y = -1.5
        goal.request.workspace_parameters.min_corner.z = -0.1
        goal.request.workspace_parameters.max_corner.x = 1.5
        goal.request.workspace_parameters.max_corner.y = 1.5
        goal.request.workspace_parameters.max_corner.z = 2.0

        position_constraint = PositionConstraint()
        position_constraint.header = target_pose.header
        position_constraint.link_name = 'tool0'
        position_constraint.target_point_offset.x = 0.0
        position_constraint.target_point_offset.y = 0.0
        position_constraint.target_point_offset.z = 0.0

        bounding_volume = BoundingVolume()
        primitive = SolidPrimitive()
        primitive.type = SolidPrimitive.SPHERE
        primitive.dimensions = [0.01]
        bounding_volume.primitives.append(primitive)

        primitive_pose = Pose()
        primitive_pose.position = target_pose.pose.position
        primitive_pose.orientation.w = 1.0
        bounding_volume.primitive_poses.append(primitive_pose)

        position_constraint.constraint_region = bounding_volume
        position_constraint.weight = 1.0

        orientation_constraint = OrientationConstraint()
        orientation_constraint.header = target_pose.header
        orientation_constraint.link_name = 'tool0'
        orientation_constraint.orientation = target_pose.pose.orientation
        # Keep the tool pointing straight down (tight on x/y), but FREE the yaw
        # about the vertical approach axis: a top-down pick works at any gripper
        # rotation, and pinning z forced IK into one wrist config -> contorted,
        # wide-swinging arm motions, especially reaching the rack behind the base.
        orientation_constraint.absolute_x_axis_tolerance = 0.1
        orientation_constraint.absolute_y_axis_tolerance = 0.1
        orientation_constraint.absolute_z_axis_tolerance = math.pi
        orientation_constraint.weight = 1.0

        constraints = Constraints()
        constraints.position_constraints.append(position_constraint)
        constraints.orientation_constraints.append(orientation_constraint)
        goal.request.goal_constraints.append(constraints)

        goal.planning_options.plan_only = False
        goal.planning_options.replan = False

        return goal

    def publish_table_collision(self):
        """Add the table to the planning scene so MoveIt plans above it.

        The UR5 is bolted to the tabletop (top at z=0.42). Without a collision
        object there, MoveIt sees empty space below the arm and plans paths
        that drive straight into the table. Modeled as a solid slab whose TOP
        sits 1 cm below the base mount (z=0.41) so the robot base / start state
        is never flagged in collision, while still blocking any downward dive.
        """
        table = CollisionObject()
        table.header.frame_id = 'world'
        table.id = 'lab_table'

        box = SolidPrimitive()
        box.type = SolidPrimitive.BOX
        box.dimensions = [2.2, 1.2, 0.40]  # matches tabletop footprint

        box_pose = Pose()
        box_pose.position.x = 0.0
        box_pose.position.y = 0.0
        box_pose.position.z = 0.21  # top at 0.41, just under the 0.42 mount
        box_pose.orientation.w = 1.0

        table.primitives.append(box)
        table.primitive_poses.append(box_pose)
        table.operation = CollisionObject.ADD

        scene = PlanningScene()
        scene.is_diff = True
        scene.world.collision_objects.append(table)
        self.planning_scene_pub.publish(scene)
        self.get_logger().info(
            'Published table collision object to planning scene'
        )

    def send_move_goal(self, target_pose, done_callback=None):
        if self.move_in_progress:
            self.get_logger().warn('Move already in progress - skipping')
            return False

        if not self.move_group_client.wait_for_server(timeout_sec=2.0):
            self.get_logger().error('MoveGroup action server not available')
            return False

        self.move_in_progress = True
        goal = self.build_move_group_goal(target_pose)
        self.get_logger().info(
            f'Sending move goal to ({target_pose.pose.position.x:.3f}, '
            f'{target_pose.pose.position.y:.3f}, '
            f'{target_pose.pose.position.z:.3f})'
        )

        future = self.move_group_client.send_goal_async(goal)
        future.add_done_callback(
            lambda f: self._goal_response_cb(f, done_callback)
        )
        return True

    def _goal_response_cb(self, future, done_callback):
        handle = future.result()
        if not handle.accepted:
            self.get_logger().error('Move goal rejected')
            self.move_in_progress = False
            if done_callback:
                done_callback(False)
            return
        self.get_logger().info('Move goal accepted')
        result_future = handle.get_result_async()
        result_future.add_done_callback(
            lambda f: self._move_result_cb(f, done_callback)
        )

    def _move_result_cb(self, future, done_callback):
        self.move_in_progress = False
        result = future.result()
        code = result.result.error_code.val
        success = (code == 1)
        if success:
            self.get_logger().info('Move succeeded')
        else:
            self.get_logger().warn(f'Move failed (code {code})')
        if done_callback:
            done_callback(success)

    # ---- State machine ----

    def state_machine_tick(self):
        if self.move_in_progress:
            return
        if self.jtc_executing:
            return

        if self.state == 'STARTUP_WAIT':
            self.startup_ticks += 1
            if self.startup_ticks < 15:
                self.get_logger().info(
                    f'Startup wait... ({self.startup_ticks}/15)'
                )
                return
            if not self.move_group_client.wait_for_server(timeout_sec=2.0):
                self.get_logger().info('Waiting for MoveGroup...')
                return
            self.get_logger().info('MoveGroup available - starting operations')
            # Register the table in the planning scene before any motion so
            # the planner never routes the arm down through the tabletop.
            self.publish_table_collision()
            self.state = 'IDLE'

        elif self.state == 'IDLE':
            self.current_tube_pose = None
            self.current_tube_model = None
            self.decoded_data = None
            self.current_slot_pose = None
            self.retry_count = 0
            self.slot_wait_ticks = 0
            self.get_logger().info('Requesting next tube...')
            msg = String()
            msg.data = 'next'
            self.tube_request_pub.publish(msg)
            self.state = 'WAITING_FOR_TUBE'
            self.publish_status('REQUESTING_TUBE')

        elif self.state == 'WAITING_FOR_TUBE':
            if self.current_tube_pose is not None:
                self.set_gripper('open')
                self.state = 'APPROACH_PICK'
                self.publish_status('APPROACHING_TUBE')
                self._do_approach_pick()

        elif self.state == 'APPROACH_PICK':
            self._do_approach_pick()

        elif self.state == 'PICK_DOWN':
            self._do_pick_down()

        elif self.state == 'MOVE_TO_SCAN':
            self._do_move_to_scan()

        elif self.state == 'WAITING_FOR_DECODE':
            if self.decoded_data is not None:
                self.get_logger().info(f'Decode complete: {self.decoded_data}')
                sort_msg = String()
                sort_msg.data = self.decoded_data
                self.sorting_barcode_pub.publish(sort_msg)
                self.state = 'WAITING_FOR_SLOT'
                self.publish_status('WAITING_FOR_SLOT')

        elif self.state == 'WAITING_FOR_SLOT':
            if self.current_slot_pose is not None:
                self.slot_wait_ticks = 0
                self.state = 'APPROACH_PLACE'
                self.publish_status('APPROACHING_TRAY')
                self._do_approach_place()
            else:
                self.slot_wait_ticks += 1
                if self.slot_wait_ticks > 5:
                    self.get_logger().warn(
                        'No slot assigned after timeout - skipping placement'
                    )
                    self.slot_wait_ticks = 0
                    self.set_gripper('open')
                    self.state = 'MOVE_HOME'

        elif self.state == 'APPROACH_PLACE':
            self._do_approach_place()

        elif self.state == 'PLACE_DOWN':
            self._do_place_down()

        elif self.state == 'MOVE_HOME':
            self._do_move_home()

    # ---- Movement actions (called from tick or success callbacks) ----

    def _do_approach_pick(self):
        pose = self.create_pose_goal(
            self.current_tube_pose.pose.position.x,
            self.current_tube_pose.pose.position.y,
            self.current_tube_pose.pose.position.z + TCP_OFFSET + APPROACH_HEIGHT,
        )
        self.send_move_goal(pose, done_callback=self._on_approach_pick_done)

    def _do_pick_down(self):
        pose = self.create_pose_goal(
            self.current_tube_pose.pose.position.x,
            self.current_tube_pose.pose.position.y,
            self.current_tube_pose.pose.position.z + TCP_OFFSET + SAFE_GRASP_CLEARANCE,
        )
        self.send_move_goal(pose, done_callback=self._on_pick_down_done)

    def _do_move_to_scan(self):
        pose = self.create_pose_goal(
            SCAN_POSITION['x'], SCAN_POSITION['y'], SCAN_POSITION['z'],
        )
        self.send_move_goal(pose, done_callback=self._on_scan_reached)

    def _do_approach_place(self):
        pose = self.create_pose_goal(
            self.current_slot_pose.pose.position.x,
            self.current_slot_pose.pose.position.y,
            self.current_slot_pose.pose.position.z + TCP_OFFSET + APPROACH_HEIGHT,
        )
        self.send_move_goal(pose, done_callback=self._on_approach_place_done)

    def _do_place_down(self):
        pose = self.create_pose_goal(
            self.current_slot_pose.pose.position.x,
            self.current_slot_pose.pose.position.y,
            self.current_slot_pose.pose.position.z + TCP_OFFSET + SAFE_PLACE_CLEARANCE,
        )
        self.send_move_goal(pose, done_callback=self._on_place_down_done)

    def _do_move_home(self):
        pose = self.create_pose_goal(
            HOME_POSITION['x'], HOME_POSITION['y'], HOME_POSITION['z'],
        )
        self.send_move_goal(pose, done_callback=self._on_home_reached)

    # ---- Failure helper ----

    def _handle_failure(self, step_name, retry_state):
        self.retry_count += 1
        if self.retry_count > self.max_retries:
            self.get_logger().error(
                f'{step_name}: max retries exceeded - skipping tube'
            )
            self.set_gripper('open')
            ack = String()
            ack.data = 'done'
            self.tube_ack_pub.publish(ack)
            self.state = 'IDLE'
            return
        self.get_logger().warn(
            f'{step_name} failed ({self.retry_count}/{self.max_retries})'
            f' - will retry in ~2s'
        )
        # Set state so the tick retries after its 2s interval
        self.state = retry_state

    # ---- Result callbacks ----
    # On success: advance state and chain to next action immediately.
    # On failure: set state back so tick retries with 2s debounce.

    def _on_approach_pick_done(self, success):
        if not success:
            self._handle_failure('Approach pick', 'APPROACH_PICK')
            return
        self.retry_count = 0
        # Virtual grasp — no physical descent needed. Closing the gripper
        # and teleporting the tube model via the Gazebo set_pose service
        # avoids any chance of knocking over neighbouring tubes.
        self.set_gripper('close')
        self._move_current_tube_to_scan()
        self.publish_status('GRASPED_TUBE')
        self.state = 'MOVE_TO_SCAN'

    def _on_pick_down_done(self, success):
        # Retained for backwards compatibility; no longer reached in the
        # virtual-grasp flow.
        if not success:
            self._handle_failure('Pick down', 'APPROACH_PICK')
            return
        self.retry_count = 0
        self.set_gripper('close')
        self._move_current_tube_to_scan()
        self.publish_status('GRASPED_TUBE')
        self.state = 'MOVE_TO_SCAN'

    def _on_scan_reached(self, success):
        if not success:
            self._handle_failure('Move to scan', 'MOVE_TO_SCAN')
            return
        self.retry_count = 0
        self.get_logger().info('At scan station - triggering camera capture')
        trigger = String()
        trigger.data = self.current_tube_model or 'scan'
        scan_target = String()
        scan_target.data = self.current_tube_model or ''
        self.scan_target_pub.publish(scan_target)
        self.camera_trigger_pub.publish(trigger)
        self.state = 'WAITING_FOR_DECODE'
        self.publish_status('SCANNING')

    def _on_approach_place_done(self, success):
        if not success:
            self._handle_failure('Approach place', 'APPROACH_PLACE')
            return
        self.retry_count = 0
        # Virtual place — teleport tube into slot from hover height.
        self._move_current_tube_to_slot()
        self.set_gripper('open')
        self.publish_status('PLACED_TUBE')
        self.state = 'MOVE_HOME'

    def _on_place_down_done(self, success):
        if not success:
            self._handle_failure('Place down', 'APPROACH_PLACE')
            return
        self.retry_count = 0
        self._move_current_tube_to_slot()
        self.set_gripper('open')
        self.publish_status('PLACED_TUBE')
        self.state = 'MOVE_HOME'

    def _on_home_reached(self, success):
        if not success:
            self._handle_failure('Move home', 'MOVE_HOME')
            return
        self.retry_count = 0
        self.get_logger().info('Cycle complete - returning to idle')
        self.publish_status('CYCLE_COMPLETE')
        ack = String()
        ack.data = 'done'
        self.tube_ack_pub.publish(ack)
        self.current_tube_model = None
        self.state = 'IDLE'


def main(args=None):
    rclpy.init(args=args)
    node = ArmControllerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
