"""Survey the Isaac factory with simulation-time commands and save its SLAM map."""
import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import PoseStamped, TwistStamped
from nav_msgs.msg import OccupancyGrid
from rosgraph_msgs.msg import Clock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-base", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--wall-limit-s", type=float, default=900.0)
    parser.add_argument("--clock-stall-s", type=float, default=8.0)
    parser.add_argument("--min-free-cells", type=int, default=12000)
    args = parser.parse_args()
    rclpy.init()
    node = rclpy.create_node("smartdrive_isaac_map_driver")
    published = node.create_publisher(TwistStamped, "/isaac/cmd_vel", 10)
    state = {"clock": 0, "map": 0, "sim_s": 0.0, "pose": None,
             "travel_m": 0.0,
             "last_map_width": 0, "last_map_height": 0,
             "free_cells": 0, "occupied_cells": 0}
    last_clock_wall = [time.monotonic()]
    previous_truth = [None]
    start_wall = time.monotonic()
    wall_deadline = start_wall + args.wall_limit_s
    report = {"checks": {}, "phases": [], "error": None, "passed": False}

    def clock(message):
        state["clock"] += 1
        new_time = message.clock.sec + message.clock.nanosec * 1e-9
        if new_time > state["sim_s"]:
            last_clock_wall[0] = time.monotonic()
        state["sim_s"] = new_time

    def mapping(message):
        state["map"] += 1
        state["last_map_width"] = message.info.width
        state["last_map_height"] = message.info.height
        state["free_cells"] = sum(value == 0 for value in message.data)
        state["occupied_cells"] = sum(value >= 65 for value in message.data)

    def truth(message):
        pose = message.pose
        q = pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y),
                         1 - 2 * (q.y * q.y + q.z * q.z))
        xy = (pose.position.x, pose.position.y)
        if previous_truth[0] is not None:
            state["travel_m"] += math.dist(previous_truth[0], xy)
        previous_truth[0] = xy
        state["pose"] = (xy[0], xy[1], yaw)

    clock_sub = node.create_subscription(Clock, "/clock", clock, 10)
    map_sub = node.create_subscription(OccupancyGrid, "/map", mapping, 10)
    truth_sub = node.create_subscription(PoseStamped, "/isaac/ground_truth", truth, 10)
    def tick(linear, angular):
        if time.monotonic() >= wall_deadline:
            raise TimeoutError("overall wall-clock limit")
        if time.monotonic() - last_clock_wall[0] > args.clock_stall_s:
            raise TimeoutError("simulation clock stalled")
        message = TwistStamped()
        message.header.stamp.sec = int(state["sim_s"])
        message.header.stamp.nanosec = int((state["sim_s"] % 1) * 1e9)
        message.twist.linear.x = linear
        message.twist.angular.z = angular
        published.publish(message)
        rclpy.spin_once(node, timeout_sec=0.08)

    try:
        ready_deadline = min(wall_deadline, time.monotonic() + 90.0)
        while time.monotonic() < ready_deadline and (state["clock"] == 0 or
               state["map"] == 0 or state["pose"] is None):
            rclpy.spin_once(node, timeout_sec=0.1)
        if state["clock"] == 0 or state["map"] == 0 or state["pose"] is None:
            raise RuntimeError(f"Isaac mapping inputs unavailable: {state}")
        # Ground truth is used only by this scripted survey driver, never by
        # SLAM, EKF, AMCL or Nav2. The route follows collision-free aisles.
        route = [(1.5, -2.2), (-1.5, -2.2), (-2.5, -1.5),
                 (-3.3, -1.0), (-3.3, 2.4), (-1.8, 2.4), (0.0, 2.4)]
        for index, target in enumerate(route):
            start_sim = state["sim_s"]
            phase_wall = time.monotonic()
            start_xy = state["pose"][:2]
            sim_limit = max(35.0, math.dist(start_xy, target) / 0.10 + 25.0)
            while True:
                if state["sim_s"] - start_sim > sim_limit:
                    raise TimeoutError(f"waypoint {index} simulation-time limit")
                x, y, yaw = state["pose"]
                distance = math.dist((x, y), target)
                if distance < 0.20:
                    tick(0.0, 0.0)
                    break
                heading = math.atan2(target[1] - y, target[0] - x)
                error = math.atan2(math.sin(heading - yaw),
                                   math.cos(heading - yaw))
                angular = max(-0.7, min(0.7, 1.6 * error))
                linear = min(0.24, 0.75 * distance) if abs(error) < 0.48 else 0.0
                tick(linear, angular)
            record = {"index": index, "target_xy": target,
                      "actual_xy": state["pose"][:2],
                      "goal_error_m": math.dist(state["pose"][:2], target),
                      "actual_sim_s": state["sim_s"] - start_sim,
                      "wall_s": time.monotonic() - phase_wall}
            report["phases"].append(record)
            print("MAP_PHASE " + json.dumps(record), flush=True)
        settle_until = state["sim_s"] + 2.0
        while state["sim_s"] < settle_until:
            tick(0.0, 0.0)
        for path in (args.map_base.with_suffix(".yaml"), args.map_base.with_suffix(".pgm")):
            path.unlink(missing_ok=True)
        args.map_base.parent.mkdir(parents=True, exist_ok=True)
        command = ["ros2", "run", "nav2_map_server", "map_saver_cli", "-f",
                   str(args.map_base), "--ros-args", "-p",
                   "save_map_timeout:=20.0"]
        result = subprocess.run(command, capture_output=True, text=True, timeout=45)
        report["map_saver_exit"] = result.returncode
        report["map_saver_output"] = (result.stdout + result.stderr)[-1800:]
        report["checks"] = {
            "all_phases": len(report["phases"]) == len(route),
            "travelled_route": state["travel_m"] >= 8.0,
            "coverage": state["free_cells"] >= args.min_free_cells,
            "map_saved": result.returncode == 0 and
                         args.map_base.with_suffix(".yaml").is_file() and
                         args.map_base.with_suffix(".pgm").is_file(),
        }
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        for _ in range(5):
            message = TwistStamped()
            message.header.stamp.sec = int(state["sim_s"])
            message.header.stamp.nanosec = int((state["sim_s"] % 1) * 1e9)
            published.publish(message)
            rclpy.spin_once(node, timeout_sec=0.05)
        report["state"] = state
        report["wall_s"] = time.monotonic() - start_wall
        report["passed"] = (report["error"] is None and
                            set(report["checks"]) ==
                            {"all_phases", "travelled_route", "coverage",
                             "map_saved"} and
                            all(report["checks"].values()))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2), flush=True)
        node.destroy_node()
        rclpy.shutdown()
    if not report["passed"]:
        raise RuntimeError("Isaac map save failed")


if __name__ == "__main__":
    main()
