"""Observe a live Isaac mission without publishing ROS commands."""
import argparse
import json
import math
from pathlib import Path
import time

import rclpy
from geometry_msgs.msg import PoseStamped, TwistStamped
from nav_msgs.msg import Odometry, Path as RosPath, OccupancyGrid
from rosgraph_msgs.msg import Clock
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import Imu, LaserScan
from tf2_ros import Buffer, TransformListener


def pose(msg):
    p, q = msg.position, msg.orientation
    return [p.x, p.y, math.atan2(2 * (q.w*q.z + q.x*q.y), 1 - 2 * (q.y*q.y + q.z*q.z))]


def twist(msg):
    return [msg.linear.x, msg.angular.z]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=170)
    args = parser.parse_args()
    rclpy.init()
    node = rclpy.create_node("smartdrive_closure_observer")
    listeners = []
    counts = {}
    latest = {}
    tf = Buffer()
    tf_listener = TransformListener(tf, node)
    begin = time.monotonic()

    def observe(topic, cls, parse, qos=10):
        counts[topic] = 0
        def callback(message):
            counts[topic] += 1
            latest[topic] = parse(message)
        listeners.append(node.create_subscription(cls, topic, callback, qos))

    def stamp(s):
        return s.sec + s.nanosec / 1e9

    observe("/clock", Clock, lambda m: stamp(m.clock), qos_profile_sensor_data)
    for topic in ("/isaac/cmd_vel", "/isaac/navigation/cmd_vel", "/isaac/ground_truth_twist"):
        observe(topic, TwistStamped, lambda m: twist(m.twist), qos_profile_sensor_data)
    for topic in ("/odometry/wheel", "/odometry/filtered"):
        observe(topic, Odometry, lambda m: {"pose": pose(m.pose.pose), "twist": twist(m.twist.twist)},
                qos_profile_sensor_data)
    for topic in ("/isaac/ground_truth", "/isaac/cart_pose"):
        observe(topic, PoseStamped, lambda m: pose(m.pose), qos_profile_sensor_data)
    observe("/imu/data", Imu, lambda m: {"yawRate": m.angular_velocity.z}, qos_profile_sensor_data)
    observe("/scan", LaserScan, lambda m: {
        "frame": m.header.frame_id, "stamp": stamp(m.header.stamp),
        "angleMin": m.angle_min, "angleIncrement": m.angle_increment,
        "ranges": [round(x, 4) if math.isfinite(x) else None for x in m.ranges],
    }, qos_profile_sensor_data)
    observe("/plan", RosPath, lambda m: [pose(p.pose)[:2] for p in m.poses], qos_profile_sensor_data)
    observe("/global_costmap/costmap", OccupancyGrid,
            lambda m: {"shape": [m.info.width, m.info.height], "occupied": m.data.count(100)},
            QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    tick = begin
    try:
        with args.output.open("w", encoding="utf-8") as stream:
            while rclpy.ok() and time.monotonic() - begin < args.seconds:
                rclpy.spin_once(node, timeout_sec=0.05)
                now = time.monotonic()
                if now < tick:
                    continue
                tick = now + 0.5
                def available(parent, child):
                    return tf.can_transform(parent, child, rclpy.time.Time())
                stream.write(json.dumps({"wall_s": now - begin, "counts": counts, "tf": {
                    "map_odom": available("map", "odom"), "odom_base": available("odom", "base_link"),
                }, "data": latest}, allow_nan=False) + "\n")
                stream.flush()
    except KeyboardInterrupt:
        pass
    finally:
        del tf_listener
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
