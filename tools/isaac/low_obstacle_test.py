"""Check test-only low blocks, cropped LiDAR and virtual front/rear stop."""
import argparse
import json
import math
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import TwistStamped
from rosgraph_msgs.msg import Clock
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Float32


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    rclpy.init()
    node = rclpy.create_node("smartdrive_low_obstacle_probe")
    state = {"clock": 0.0, "front": None, "rear": None,
             "scan_front": None, "scan_bounds": None,
             "speed": None}
    sub = []
    sub.append(node.create_subscription(Clock, "/clock",
                lambda m: state.__setitem__("clock", m.clock.sec +
                                             m.clock.nanosec * 1e-9), 10))
    for side in ("front", "rear"):
        sub.append(node.create_subscription(
            Float32, f"/isaac/proximity/{side}_m",
            lambda m, key=side: state.__setitem__(key, m.data), 10))

    def scan(msg):
        if not msg.ranges:
            return
        index = round((0.0 - msg.angle_min) / msg.angle_increment)
        state["scan_front"] = float(msg.ranges[index])
        state["scan_bounds"] = (msg.angle_min, msg.angle_max)

    def speed(msg):
        state["speed"] = math.hypot(msg.twist.linear.x, msg.twist.linear.y)

    sub.append(node.create_subscription(LaserScan, "/scan", scan,
                                        qos_profile_sensor_data))
    sub.append(node.create_subscription(TwistStamped,
               "/isaac/ground_truth_twist", speed, 10))
    pub = node.create_publisher(TwistStamped, "/isaac/cmd_vel", 10)
    report = {"checks": {}, "error": None, "passed": False, "runs": []}
    try:
        ready = time.monotonic() + 60
        while time.monotonic() < ready and (state["clock"] <= 0 or not all(
                state[key] is not None for key in
                ("front", "rear", "scan_front", "speed"))):
            rclpy.spin_once(node, timeout_sec=0.1)
        if state["clock"] <= 0 or any(state[key] is None for key in
               ("front", "rear", "scan_front", "speed")):
            raise TimeoutError("proximity, scan or truth speed missing")
        report["initial"] = state.copy()
        for direction in (1.0, -1.0):
            max_speed = 0.0
            start_sim, start_wall = state["clock"], time.monotonic()
            while state["clock"] - start_sim < 2.0:
                if time.monotonic() - start_wall > 15.0:
                    raise TimeoutError("simulation clock stalled during low-block test")
                command = TwistStamped()
                command.header.stamp.sec = int(state["clock"])
                command.header.stamp.nanosec = int((state["clock"] % 1) * 1e9)
                command.twist.linear.x = 0.15 * direction
                pub.publish(command)
                rclpy.spin_once(node, timeout_sec=0.05)
                max_speed = max(max_speed, state["speed"] or 0.0)
            report["runs"].append({"direction": direction,
                                   "max_actual_speed_m_s": max_speed,
                                   "elapsed_sim_s": state["clock"] - start_sim,
                                   "elapsed_wall_s": time.monotonic() - start_wall,
                                   "distance_m": state["front" if direction > 0
                                                       else "rear"]})
        pub.publish(TwistStamped())
        report["checks"] = {
            "low_front_detected": 0.05 < state["front"] < 0.45,
            "low_rear_detected": 0.05 < state["rear"] < 0.45,
            "front_lidar_blind": (not math.isfinite(state["scan_front"]) or
                                  state["scan_front"] > 1.0),
            "rear_outside_lidar_fov": (state["scan_bounds"][0] > -math.pi and
                                       state["scan_bounds"][1] < math.pi),
            "forward_actual_stop": report["runs"][0]["max_actual_speed_m_s"] < 0.035,
            "reverse_actual_stop": report["runs"][1]["max_actual_speed_m_s"] < 0.035,
        }
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        required = {"low_front_detected", "low_rear_detected",
                    "front_lidar_blind", "rear_outside_lidar_fov",
                    "forward_actual_stop", "reverse_actual_stop"}
        report["passed"] = (report["error"] is None and
                            set(report["checks"]) == required and
                            all(report["checks"].values()))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n",
                               encoding="utf-8")
        print("LOW_BLOCK_REPORT " + json.dumps(report), flush=True)
        node.destroy_node()
        rclpy.shutdown()
    if not report["passed"]:
        raise RuntimeError("low obstacle protection unverified")


if __name__ == "__main__":
    main()
