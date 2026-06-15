"""Tray manager node.

Tracks the state of all output trays — which slots are occupied and
which are available. Each tray has a small grid of slots (2x2 = 4 slots).

When the sorting logic requests placement in a tray, this node returns
the exact slot coordinates within that tray.
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import PoseStamped

# Each output tray center position (matches world file)
TRAY_POSITIONS = {
    'output_tray_a_pos':  {'x': 0.30, 'y': -0.40},
    'output_tray_a_neg':  {'x': 0.45, 'y': -0.40},
    'output_tray_b_pos':  {'x': 0.60, 'y': -0.40},
    'output_tray_b_neg':  {'x': 0.75, 'y': -0.40},
    'output_tray_ab_pos': {'x': 0.30, 'y': -0.25},
    'output_tray_ab_neg': {'x': 0.45, 'y': -0.25},
    'output_tray_o_pos':  {'x': 0.60, 'y': -0.25},
    'output_tray_o_neg':  {'x': 0.75, 'y': -0.25},
    'rejection_tray':     {'x': 0.90, 'y': -0.25},
    'overflow_tray':      {'x': 0.90, 'y': -0.40},
}

# Slot offsets within a tray (2x2 grid, each slot ~2cm apart)
SLOT_OFFSETS = [
    (-0.015, -0.015),
    ( 0.015, -0.015),
    (-0.015,  0.015),
    ( 0.015,  0.015),
]

PLACEMENT_Z = 0.50  # Height above table for tube placement


class TrayManagerNode(Node):
    """Manages output tray slot allocation."""

    def __init__(self):
        super().__init__('tray_manager')

        # Track how many tubes are in each tray (slot index)
        self.tray_occupancy = {tray_id: 0 for tray_id in TRAY_POSITIONS}

        # Subscribe to tray allocation requests from sorting logic
        self.tray_request_sub = self.create_subscription(
            String, '/sorting/target_tray_id', self.allocate_slot, 10
        )

        # Publish the exact slot pose for placement
        self.slot_pose_pub = self.create_publisher(
            PoseStamped, '/tray_manager/slot_pose', 10
        )

        # Publish status updates
        self.status_pub = self.create_publisher(
            String, '/tray_manager/status', 10
        )

        self.get_logger().info('Tray manager node started')

    def allocate_slot(self, msg: String):
        """Find the next available slot in the requested tray."""
        requested_tray_id = msg.data.strip()
        tray_id = requested_tray_id

        if tray_id not in TRAY_POSITIONS:
            self.get_logger().error(
                f'Unknown tray: {tray_id}. Sending to rejection tray.'
            )
            tray_id = 'rejection_tray'

        slot_index = self.tray_occupancy[tray_id]

        # If normal tray is full, redirect to overflow tray
        if slot_index >= len(SLOT_OFFSETS):
            self.get_logger().warn(
                f'Tray {tray_id} is full! Redirecting to overflow tray.'
            )

            status_msg = String()
            status_msg.data = f'FULL:{tray_id}:REDIRECT_TO_OVERFLOW'
            self.status_pub.publish(status_msg)

            tray_id = 'overflow_tray'
            slot_index = self.tray_occupancy[tray_id]

        # If overflow tray is also full, redirect to rejection tray
        if slot_index >= len(SLOT_OFFSETS):
            self.get_logger().warn(
                'Overflow tray is full! Redirecting to rejection tray.'
            )

            status_msg = String()
            status_msg.data = 'FULL:overflow_tray:REDIRECT_TO_REJECTION'
            self.status_pub.publish(status_msg)

            tray_id = 'rejection_tray'
            slot_index = self.tray_occupancy[tray_id]

        # If rejection tray is also full, stop safely
        if slot_index >= len(SLOT_OFFSETS):
            self.get_logger().error(
                'Rejection tray is also full. No available slot for placement.'
            )

            status_msg = String()
            status_msg.data = 'ERROR:ALL_FALLBACK_TRAYS_FULL'
            self.status_pub.publish(status_msg)
            return

        # Calculate slot position
        tray_pos = TRAY_POSITIONS[tray_id]
        dx, dy = SLOT_OFFSETS[slot_index]

        pose_msg = PoseStamped()
        pose_msg.header.stamp = self.get_clock().now().to_msg()
        pose_msg.header.frame_id = 'world'
        pose_msg.pose.position.x = tray_pos['x'] + dx
        pose_msg.pose.position.y = tray_pos['y'] + dy
        pose_msg.pose.position.z = PLACEMENT_Z
        pose_msg.pose.orientation.w = 1.0

        self.slot_pose_pub.publish(pose_msg)

        # Mark slot as occupied
        self.tray_occupancy[tray_id] = slot_index + 1

        self.get_logger().info(
            f'Allocated slot {slot_index} in {tray_id} at '
            f'({pose_msg.pose.position.x:.3f}, '
            f'{pose_msg.pose.position.y:.3f})'
        )

        # Publish status
        status_msg = String()
        status_msg.data = (
            f'OK:{tray_id}:slot{slot_index}:'
            f'{self.tray_occupancy[tray_id]}/{len(SLOT_OFFSETS)}'
        )
        self.status_pub.publish(status_msg)


def main(args=None):
    rclpy.init(args=args)
    node = TrayManagerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
