"""Gripper controller node.

Provides a simple service interface for the arm controller to open/close
the simulated gripper. In this mock-hardware simulation, the gripper state
is tracked logically — a tube is considered "grasped" when the gripper
closes and "released" when it opens. The node publishes gripper joint
positions and a status topic.
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Float64MultiArray


class GripperControllerNode(Node):
    """Simulates a two-finger gripper for tube grasping."""

    OPEN_POSITION = [0.005, 0.005]    # Both fingers wide open
    CLOSED_POSITION = [-0.005, -0.005]  # Both fingers closed on tube

    def __init__(self):
        super().__init__('gripper_controller')

        self.is_grasping = False

        # Subscribe to gripper commands ("open" or "close")
        self.command_sub = self.create_subscription(
            String, '/gripper/command', self.command_callback, 10
        )

        # Publish gripper finger joint positions to ros2_control
        self.joint_pub = self.create_publisher(
            Float64MultiArray, '/gripper_controller/commands', 10
        )

        # Publish gripper status
        self.status_pub = self.create_publisher(
            String, '/gripper/status', 10
        )

        # Set initial state (open)
        self._publish_positions(self.OPEN_POSITION)
        self._publish_status('OPEN')

        self.get_logger().info('Gripper controller started (open)')

    def command_callback(self, msg: String):
        """Handle gripper open/close commands."""
        cmd = msg.data.strip().lower()

        if cmd == 'close':
            self.is_grasping = True
            self._publish_positions(self.CLOSED_POSITION)
            self._publish_status('CLOSED')
            self.get_logger().info('Gripper closed — grasping')

        elif cmd == 'open':
            self.is_grasping = False
            self._publish_positions(self.OPEN_POSITION)
            self._publish_status('OPEN')
            self.get_logger().info('Gripper opened — released')

        else:
            self.get_logger().warn(f'Unknown gripper command: {cmd}')

    def _publish_positions(self, positions):
        """Publish finger joint positions."""
        msg = Float64MultiArray()
        msg.data = positions
        self.joint_pub.publish(msg)

    def _publish_status(self, status):
        """Publish gripper status string."""
        msg = String()
        msg.data = status
        self.status_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = GripperControllerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
