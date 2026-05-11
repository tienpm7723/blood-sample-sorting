"""Tube detector node.

Publishes the poses of unprocessed sample tubes in the input tray.
In the initial implementation, tube positions are known from the
world file (static grid layout). The node publishes the next tube
pose when requested by the arm controller.
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import PoseStamped

# Predefined tube positions in the input tray (from world file)
# Grid layout: 4 tubes in a 2x2 pattern within the input tray
TUBE_POSITIONS = [
    {'x': -0.54, 'y': -0.06, 'z': 0.50, 'id': 'sample_tube_1'},
    {'x': -0.54, 'y':  0.00, 'z': 0.50, 'id': 'sample_tube_2'},
    {'x': -0.54, 'y':  0.06, 'z': 0.50, 'id': 'sample_tube_3'},
    {'x': -0.48, 'y': -0.06, 'z': 0.50, 'id': 'sample_tube_4'},
]


class TubeDetectorNode(Node):
    """Publishes positions of tubes in the input tray."""

    def __init__(self):
        super().__init__('tube_detector')

        self.current_index = 0

        # Publish tube pose for arm to pick
        self.tube_pose_pub = self.create_publisher(
            PoseStamped, '/tube_detector/next_tube', 10
        )

        # Subscribe to "next tube" requests from the arm controller
        self.request_sub = self.create_subscription(
            String, '/tube_detector/request', self.request_callback, 10
        )

        # Subscribe to acknowledgment that tube was sorted
        self.ack_sub = self.create_subscription(
            String, '/tube_detector/ack', self.ack_callback, 10
        )

        # Publish status
        self.status_pub = self.create_publisher(
            String, '/tube_detector/status', 10
        )

        self.get_logger().info(
            f'Tube detector started with {len(TUBE_POSITIONS)} tubes'
        )

    def request_callback(self, msg: String):
        """Publish the next unprocessed tube position."""
        if self.current_index >= len(TUBE_POSITIONS):
            self.get_logger().info('All tubes have been processed')
            status_msg = String()
            status_msg.data = 'EMPTY'
            self.status_pub.publish(status_msg)
            return

        tube = TUBE_POSITIONS[self.current_index]

        pose_msg = PoseStamped()
        pose_msg.header.stamp = self.get_clock().now().to_msg()
        pose_msg.header.frame_id = 'world'
        pose_msg.pose.position.x = tube['x']
        pose_msg.pose.position.y = tube['y']
        pose_msg.pose.position.z = tube['z']
        pose_msg.pose.orientation.w = 1.0  # Upright

        self.tube_pose_pub.publish(pose_msg)

        self.get_logger().info(
            f'Published tube {self.current_index + 1}/{len(TUBE_POSITIONS)}: '
            f'{tube["id"]} at ({tube["x"]}, {tube["y"]}, {tube["z"]})'
        )

        # Publish status
        status_msg = String()
        status_msg.data = (
            f'TUBE:{tube["id"]}:{self.current_index + 1}/{len(TUBE_POSITIONS)}'
        )
        self.status_pub.publish(status_msg)

    def ack_callback(self, msg: String):
        """Advance to next tube after current one has been sorted."""
        self.current_index += 1
        self.get_logger().info(
            f'Tube acknowledged — advancing to index {self.current_index}'
        )


def main(args=None):
    rclpy.init(args=args)
    node = TubeDetectorNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
