"""Measure Isaac Sim sensor topic arrival in the WSL Jazzy workspace."""
import argparse
import json
import time
from pathlib import Path

import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import OccupancyGrid, Odometry
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import CameraInfo, Image, Imu, JointState, LaserScan
from tf2_msgs.msg import TFMessage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--output", required=True)
    parser.add_argument("--overview-png")
    args = parser.parse_args()
    rclpy.init()
    node = rclpy.create_node("smartdrive_isaac_topic_verifier")
    qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
    report = {"duration_wall_s": args.seconds, "topics": {}}
    image_saved = [False]

    def callback(name):
        def observe(message):
            item = report["topics"].setdefault(name, {"count": 0})
            item["count"] += 1
            if name == "/clock":
                item["last_sim_s"] = message.clock.sec + message.clock.nanosec * 1e-9
            elif hasattr(message, "header"):
                item["frame_id"] = message.header.frame_id
                item["last_stamp_s"] = (message.header.stamp.sec +
                                         message.header.stamp.nanosec * 1e-9)
            if isinstance(message, LaserScan):
                item.update(samples=len(message.ranges), angle_min=message.angle_min,
                            angle_max=message.angle_max, range_min=message.range_min,
                            range_max=message.range_max)
            elif isinstance(message, Image):
                item.update(width=message.width, height=message.height,
                            encoding=message.encoding)
                if (name == "/isaac/overview" and args.overview_png and
                        not image_saved[0] and item["count"] >= 5 and
                        message.encoding == "rgb8"):
                    from PIL import Image as PILImage
                    target = Path(args.overview_png)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    rgb = PILImage.frombytes("RGB", (message.width, message.height),
                                             bytes(message.data), "raw", "RGB",
                                             message.step, 1)
                    rgb.save(target)
                    image_saved[0] = True
                    report["overview_png"] = str(target)
            elif isinstance(message, CameraInfo):
                item.update(width=message.width, height=message.height)
            elif isinstance(message, Odometry):
                item.update(child_frame_id=message.child_frame_id,
                            x_m=message.pose.pose.position.x,
                            y_m=message.pose.pose.position.y,
                            linear_mps=message.twist.twist.linear.x)
            elif isinstance(message, PoseStamped):
                item.update(x_m=message.pose.position.x,
                            y_m=message.pose.position.y,
                            z_m=message.pose.position.z)
            elif isinstance(message, JointState):
                item["joint_names"] = list(message.name)
            elif isinstance(message, OccupancyGrid):
                item.update(width=message.info.width, height=message.info.height,
                            resolution_m=message.info.resolution,
                            occupied_cells=sum(value > 50 for value in message.data),
                            free_cells=sum(value == 0 for value in message.data))
            elif isinstance(message, TFMessage):
                frames = item.setdefault("frames", [])
                for transform in message.transforms:
                    pair = transform.header.frame_id + "->" + transform.child_frame_id
                    if pair not in frames:
                        frames.append(pair)
        return observe

    subscriptions = [
        node.create_subscription(Clock, "/clock", callback("/clock"), 10),
        node.create_subscription(LaserScan, "/scan", callback("/scan"), qos),
        node.create_subscription(Imu, "/imu/data", callback("/imu/data"), qos),
        node.create_subscription(Image, "/camera/image_raw",
                                 callback("/camera/image_raw"), qos),
        node.create_subscription(Image, "/isaac/overview",
                                 callback("/isaac/overview"), qos),
        node.create_subscription(CameraInfo, "/camera/camera_info",
                                 callback("/camera/camera_info"), qos),
        node.create_subscription(Odometry, "/odometry/wheel",
                                 callback("/odometry/wheel"), qos),
        node.create_subscription(Odometry, "/odometry/filtered",
                                 callback("/odometry/filtered"), qos),
        node.create_subscription(JointState, "/joint_states",
                                 callback("/joint_states"), qos),
        node.create_subscription(PoseStamped, "/isaac/ground_truth",
                                 callback("/isaac/ground_truth"), qos),
        node.create_subscription(OccupancyGrid, "/map", callback("/map"), qos),
        node.create_subscription(TFMessage, "/tf", callback("/tf"), qos),
    ]
    end = time.monotonic() + args.seconds
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.25)
    with open(args.output, "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
