#!/usr/bin/env python3
"""Publish the launch-selected backend so mission dispatch can reject STM32."""
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String


def main():
    rclpy.init()
    node = Node('smartdrive_backend_identity')
    node.declare_parameter('backend', 'unknown')
    backend = node.get_parameter('backend').value
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                     reliability=ReliabilityPolicy.RELIABLE)
    publisher = node.create_publisher(String, '/smartdrive/backend', qos)
    node.create_timer(1.0, lambda: publisher.publish(String(data=backend)))
    try: rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
