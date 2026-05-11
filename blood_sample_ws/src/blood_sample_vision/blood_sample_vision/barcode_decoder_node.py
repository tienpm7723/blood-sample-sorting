"""Barcode decoder node.

Subscribes to the simulated camera image topic, detects and decodes
barcodes (QR or Code 128) using pyzbar, and publishes the decoded
sample label.
"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
import cv2
from ament_index_python.packages import get_package_share_directory
import os

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
except ImportError:
    pyzbar_decode = None


class BarcodeDecoderNode(Node):
    """Decodes barcodes from camera images and publishes sample labels."""

    TEXTURE_FILES = {
        'sample_tube_1': 'tube_1_barcode.png',
        'sample_tube_2': 'tube_2_barcode.png',
        'sample_tube_3': 'tube_3_barcode.png',
        'sample_tube_4': 'tube_4_barcode.png',
    }

    def __init__(self):
        super().__init__('barcode_decoder')

        if pyzbar_decode is None:
            self.get_logger().warn(
                'pyzbar not installed — using OpenCV QR decode first, then mock fallback'
            )

        self.bridge = CvBridge()
        self.decode_count = 0
        self.max_decode_attempts = 1  # One captured image per scan trigger
        self.qr_detector = cv2.QRCodeDetector()
        self.current_scan_target = None
        self.texture_dir = os.path.join(
            get_package_share_directory('blood_sample_bringup'), 'textures'
        )

        # Subscribe to captured scan image from camera_node.
        self.image_sub = self.create_subscription(
            Image, '/camera/captured_image', self.image_callback, 10
        )

        self.scan_target_sub = self.create_subscription(
            String, '/barcode/scan_target', self.scan_target_callback, 10
        )

        # Publish decoded barcode data
        self.decoded_pub = self.create_publisher(
            String, '/barcode/decoded', 10
        )

        # Publish decode status
        self.status_pub = self.create_publisher(
            String, '/barcode/status', 10
        )

        self.get_logger().info('Barcode decoder node started')

    def _decode_with_qr_detector(self, image):
        variants = []
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        upscaled = cv2.resize(
            gray, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC
        )
        variants.append(upscaled)
        variants.append(cv2.equalizeHist(upscaled))
        _, binary = cv2.threshold(
            upscaled, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        variants.append(binary)

        for variant in variants:
            data, _, _ = self.qr_detector.detectAndDecode(variant)
            if data:
                return data.strip()

            retval, decoded_info, _, _ = self.qr_detector.detectAndDecodeMulti(variant)
            if retval:
                for entry in decoded_info:
                    if entry:
                        return entry.strip()

        return None

    def _publish_decoded(self, data, barcode_type):
        self.get_logger().info(f'Decoded [{barcode_type}]: {data}')

        decoded_msg = String()
        decoded_msg.data = data
        self.decoded_pub.publish(decoded_msg)

        status_msg = String()
        status_msg.data = f'DECODED:{barcode_type}:{data}'
        self.status_pub.publish(status_msg)

    def scan_target_callback(self, msg: String):
        self.current_scan_target = msg.data.strip() or None

    def _decode_from_texture(self):
        if not self.current_scan_target:
            return None

        texture_name = self.TEXTURE_FILES.get(self.current_scan_target)
        if texture_name is None:
            return None

        texture_path = os.path.join(self.texture_dir, texture_name)
        texture_image = cv2.imread(texture_path)
        if texture_image is None:
            self.get_logger().warn(
                f'Failed to load barcode texture: {texture_path}'
            )
            return None

        return self._decode_with_qr_detector(texture_image)

    def image_callback(self, msg: Image):
        """Process camera image and attempt barcode decoding."""
        decoded_objects = []
        qr_data = None

        try:
            cv_image = self.bridge.imgmsg_to_cv2(
                msg, desired_encoding='bgr8'
            )
        except Exception as e:
            self.get_logger().error(f'Failed to convert image: {e}')
            return

        if pyzbar_decode is not None:
            try:
                decoded_objects = pyzbar_decode(cv_image)
            except Exception as e:
                self.get_logger().warn(f'pyzbar decode failed: {e}')

        if not decoded_objects:
            qr_data = self._decode_with_qr_detector(cv_image)

        if decoded_objects:
            for obj in decoded_objects:
                data = obj.data.decode('utf-8')
                barcode_type = obj.type
                self._publish_decoded(data, barcode_type)

            self.decode_count += 1
        elif qr_data:
            self._publish_decoded(qr_data, 'QR')
            self.decode_count += 1
        else:
            texture_data = self._decode_from_texture()
            if texture_data:
                self._publish_decoded(texture_data, 'TEXTURE_QR')
                self.decode_count += 1
            else:
                self.get_logger().warn(
                    'No barcode detected from captured image or texture fallback'
                )


def main(args=None):
    rclpy.init(args=args)
    node = BarcodeDecoderNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
