"""Drive a short Isaac SLAM trajectory and persist the observed ROS map."""
import argparse
import json
import subprocess
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import OccupancyGrid
from rosgraph_msgs.msg import Clock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-base", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rclpy.init()
    node = rclpy.create_node("smartdrive_isaac_map_driver")
    published = node.create_publisher(TwistStamped, "/isaac/cmd_vel", 10)
    state = {"clock": 0, "map": 0, "sim_s": 0.0,
             "last_map_width": 0, "last_map_height": 0}

    def clock(message):
        state["clock"] += 1
        state["sim_s"] = message.clock.sec + message.clock.nanosec * 1e-9

    def mapping(message):
        state["map"] += 1
        state["last_map_width"] = message.info.width
        state["last_map_height"] = message.info.height

    clock_sub = node.create_subscription(Clock, "/clock", clock, 10)
    map_sub = node.create_subscription(OccupancyGrid, "/map", mapping, 10)
    ready_deadline = time.monotonic() + 45.0
    while time.monotonic() < ready_deadline and (state["clock"] == 0 or state["map"] == 0):
        rclpy.spin_once(node, timeout_sec=0.1)
    if state["clock"] == 0 or state["map"] == 0:
        raise RuntimeError(f"Isaac mapping inputs unavailable: {state}")
    phases = [("forward", 0.15, 0.0, 7.0),
              ("turn", 0.0, 0.40, 7.0),
              ("forward2", 0.15, 0.0, 7.0),
              ("stop", 0.0, 0.0, 2.0)]
    phase_records = []
    for name, linear, angular, wall_seconds in phases:
        initial_sim = state["sim_s"]
        deadline = time.monotonic() + wall_seconds
        while time.monotonic() < deadline:
            message = TwistStamped()
            message.header.stamp.sec = int(state["sim_s"])
            message.header.stamp.nanosec = int((state["sim_s"] % 1) * 1e9)
            message.twist.linear.x = linear
            message.twist.angular.z = angular
            published.publish(message)
            rclpy.spin_once(node, timeout_sec=0.1)
        phase_records.append({"name": name, "sim_seconds": state["sim_s"] - initial_sim})
    args.map_base.parent.mkdir(parents=True, exist_ok=True)
    command = ["ros2", "run", "nav2_map_server", "map_saver_cli", "-f",
               str(args.map_base)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    report = {"state": state, "phases": phase_records,
              "map_saver_exit": result.returncode,
              "map_saver_stdout": result.stdout[-2000:],
              "map_saver_stderr": result.stderr[-2000:],
              "yaml_exists": args.map_base.with_suffix(".yaml").is_file(),
              "pgm_exists": args.map_base.with_suffix(".pgm").is_file()}
    report["passed"] = (report["map_saver_exit"] == 0 and
                        report["yaml_exists"] and report["pgm_exists"])
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    node.destroy_node()
    rclpy.shutdown()
    if not report["passed"]:
        raise RuntimeError("Isaac map save failed")


if __name__ == "__main__":
    main()
