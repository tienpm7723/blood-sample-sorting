"""Camera node.

Manages the simulated camera at the scanning station.
Captures images on demand and publishes them for the barcode decoder.
In simulation, the Gazebo camera sensor publishes directly, so this
node primarily manages the capture lifecycle and provides a service
interface.
"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
from ament_index_python.packages import get_package_share_directory
import cv2
import os


class CameraNode(Node):
    """Manages the scanning station camera."""

    TEXTURE_FILES = {
        'sample_tube_1': 'tube_1_barcode.png',
        'sample_tube_2': 'tube_2_barcode.png',
        'sample_tube_3': 'tube_3_barcode.png',
        'sample_tube_4': 'tube_4_barcode.png',
    }

    def __init__(self):
        super().__init__('camera_node')

        self.latest_image = None
        self.current_scan_target = None
        self.bridge = CvBridge()
        self.texture_dir = os.path.join(
            get_package_share_directory('blood_sample_bringup'), 'textures'
        )

        # Subscribe to raw camera feed from Gazebo
        self.image_sub = self.create_subscription(
            Image, '/scan_camera/image_raw', self.image_callback, 10
        )

        # Publish captured image for barcode decoder
        self.capture_pub = self.create_publisher(
            Image, '/camera/captured_image', 10
        )

        # Subscribe to capture trigger from arm controller
        self.trigger_sub = self.create_subscription(
            String, '/camera/trigger', self.trigger_callback, 10
        )

        self.scan_target_sub = self.create_subscription(
            String, '/barcode/scan_target', self.scan_target_callback, 10
        )

        self.get_logger().info('Camera node started')

    def image_callback(self, msg: Image):
        """Store the latest camera frame."""
        self.latest_image = msg

    def scan_target_callback(self, msg: String):
        """Track which tube model is currently at scan station."""
        self.current_scan_target = msg.data.strip() or None

    def _load_target_texture(self):
        if not self.current_scan_target:
            return None

        texture_file = self.TEXTURE_FILES.get(self.current_scan_target)
        if not texture_file:
            return None

        texture_path = os.path.join(self.texture_dir, texture_file)
        texture = cv2.imread(texture_path, cv2.IMREAD_COLOR)
        return texture

    def _augment_with_texture(self, image):
        texture = self._load_target_texture()
        if texture is None:
            return image

        h, w = image.shape[:2]
        side = max(220, min(h, w) // 3)
        qr = cv2.resize(texture, (side, side), interpolation=cv2.INTER_NEAREST)

        # Place a high-contrast scan card near image center.
        cx, cy = w // 2, h // 2
        x0 = max(0, cx - side // 2)
        y0 = max(0, cy - side // 2)
        x1 = min(w, x0 + side)
        y1 = min(h, y0 + side)

        card_margin = 14
        card_x0 = max(0, x0 - card_margin)
        card_y0 = max(0, y0 - card_margin)
        card_x1 = min(w, x1 + card_margin)
        card_y1 = min(h, y1 + card_margin)
        image[card_y0:card_y1, card_x0:card_x1] = 255
        image[y0:y1, x0:x1] = qr[:(y1 - y0), :(x1 - x0)]
        return image

    def trigger_callback(self, msg: String):
        """Capture and publish the current camera frame."""
        requested_target = msg.data.strip()
        if requested_target in self.TEXTURE_FILES:
            self.current_scan_target = requested_target

        if self.latest_image is not None:
            try:
                image = self.bridge.imgmsg_to_cv2(
                    self.latest_image, desired_encoding='bgr8'
                )
                image = self._augment_with_texture(image)
                out_msg = self.bridge.cv2_to_imgmsg(image, encoding='bgr8')
                out_msg.header = self.latest_image.header
                self.capture_pub.publish(out_msg)
                self.get_logger().info('Image captured and published')
            except Exception as exc:
                self.get_logger().warn(
                    f'Capture augmentation failed, publishing raw image: {exc}'
                )
                self.capture_pub.publish(self.latest_image)
        else:
            self.get_logger().warn('No image available for capture')


def main(args=None):
    rclpy.init(args=args)
    node = CameraNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
