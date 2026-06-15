"""Sorting logic node.

Subscribes to decoded barcode labels and maps each sample to the
correct output tray based on blood type (ABO + Rh factor).

Publishes the target tray ID and slot pose for the arm controller.
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import PoseStamped

# Blood type -> output tray mapping (tray positions on the table)
BLOOD_TYPE_TRAY_MAP = {
    'A+':  {'tray_id': 'output_tray_a_pos',  'x': 0.30, 'y': -0.40, 'z': 0.46},
    'A-':  {'tray_id': 'output_tray_a_neg',  'x': 0.45, 'y': -0.40, 'z': 0.46},
    'B+':  {'tray_id': 'output_tray_b_pos',  'x': 0.60, 'y': -0.40, 'z': 0.46},
    'B-':  {'tray_id': 'output_tray_b_neg',  'x': 0.75, 'y': -0.40, 'z': 0.46},
    'AB+': {'tray_id': 'output_tray_ab_pos', 'x': 0.30, 'y': -0.25, 'z': 0.46},
    'AB-': {'tray_id': 'output_tray_ab_neg', 'x': 0.45, 'y': -0.25, 'z': 0.46},
    'O+':  {'tray_id': 'output_tray_o_pos',  'x': 0.60, 'y': -0.25, 'z': 0.46},
    'O-':  {'tray_id': 'output_tray_o_neg',  'x': 0.75, 'y': -0.25, 'z': 0.46},
    'REJECT': {'tray_id': 'rejection_tray', 'x': 0.90, 'y': -0.25, 'z': 0.46},
    'OVERFLOW': {'tray_id': 'overflow_tray', 'x': 0.90, 'y': -0.40, 'z': 0.46},
}


class SortingLogicNode(Node):
    """Maps decoded barcode labels to target output tray poses."""

    def __init__(self):
        super().__init__('sorting_logic')

        # Subscribe to decoded barcode data (forwarded by arm controller)
        self.barcode_sub = self.create_subscription(
            String, '/sorting/barcode', self.barcode_callback, 10
        )

        # Publish target placement pose
        self.target_pub = self.create_publisher(
            PoseStamped, '/sorting/target_pose', 10
        )

        # Publish tray ID for tray manager
        self.tray_id_pub = self.create_publisher(
            String, '/sorting/target_tray_id', 10
        )

        self.get_logger().info('Sorting logic node started')

    # Helper function to publish tray ID and pose
    def publish_target(self, tray_key: str, sample_id: str = 'UNKNOWN'):
        tray_info = BLOOD_TYPE_TRAY_MAP[tray_key]

        self.get_logger().info(
            f'Sample {sample_id} -> {tray_info["tray_id"]}'
        )

        tray_msg = String()
        tray_msg.data = tray_info['tray_id']
        self.tray_id_pub.publish(tray_msg)

        pose_msg = PoseStamped()
        pose_msg.header.stamp = self.get_clock().now().to_msg()
        pose_msg.header.frame_id = 'world'
        pose_msg.pose.position.x = tray_info['x']
        pose_msg.pose.position.y = tray_info['y']
        pose_msg.pose.position.z = tray_info['z']
        pose_msg.pose.orientation.w = 1.0
        self.target_pub.publish(pose_msg)

    # Helper function for invalid barcode
    def send_to_rejection(self, reason: str, raw_data: str):
        self.get_logger().warn(
            f'{reason}. Sending to rejection tray. Raw data: "{raw_data}"'
        )
        self.publish_target('REJECT', sample_id='UNKNOWN')

    

    def barcode_callback(self, msg: String):
        """Parse barcode data and determine target tray."""
        raw_data = msg.data.strip()
        self.get_logger().info(f'Received barcode data: {raw_data}')

        # Handle empty / unreadable barcode
        if raw_data == '' or raw_data.upper() in ['UNREADABLE', 'UNKNOWN', 'INVALID', 'NO_QR']:
            self.send_to_rejection('Unreadable barcode', raw_data)
            return

        # Expected format: "blood_type:sample_id" e.g. "A+:SAMPLE001"
        parts = raw_data.split(':')

        # Invalid format goes to rejection tray instead of return only
        if len(parts) < 2:
            self.send_to_rejection('Invalid barcode format', raw_data)
            return

        blood_type = parts[0].strip().upper()
        sample_id = parts[1].strip()

        # Handle missing blood type or sample ID
        if blood_type == '' or sample_id == '':
            self.send_to_rejection('Missing blood type or sample ID', raw_data)
            return

        # Unknown blood type goes to rejection tray
        if blood_type not in BLOOD_TYPE_TRAY_MAP:
            self.get_logger().error(f'Unknown blood type: {blood_type}')
            self.publish_target('REJECT', sample_id=sample_id)
            return

        self.get_logger().info(
            f'Sample {sample_id} (type {blood_type}) -> {BLOOD_TYPE_TRAY_MAP[blood_type]["tray_id"]}'
        )

        # use publish_target function
        self.publish_target(blood_type, sample_id)


def main(args=None):
    rclpy.init(args=args)
    node = SortingLogicNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
