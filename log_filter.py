import rclpy
from rcl_interfaces.msg import Log
import time

rclpy.init()
node = rclpy.create_node('log_filter')

def cb(msg):
    if 'controller_manager' not in msg.name and 'No clock' not in msg.msg:
        print(f'[{msg.name}] {msg.msg}', flush=True)

node.create_subscription(Log, '/rosout', cb, 100)

end = time.time() + 25
while time.time() < end:
    rclpy.spin_once(node, timeout_sec=0.5)

node.destroy_node()
rclpy.shutdown()
