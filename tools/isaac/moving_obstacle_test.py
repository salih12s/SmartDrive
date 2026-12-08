"""Measure moving-cart scan, costmap and Nav2 replanning in Isaac Sim."""
import argparse
import json
import math
import time
from pathlib import Path

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import OccupancyGrid

from nav_test import Probe


class DynamicProbe(Probe):
    def __init__(self):
        self.cart = None
        self.cart_positions = []
        self.scan_hits = []
        self.costmap_hits = []
        self.paths_xy = []
        self.path_clearances = []
        super().__init__()
        self.subs += [
            self.node.create_subscription(PoseStamped, "/isaac/cart_pose",
                                          self.on_cart, 10),
            self.node.create_subscription(OccupancyGrid, "/global_costmap/costmap",
                                          self.on_costmap, 10),
        ]

    def on_cart(self, msg):
        self.cart = msg
        self.cart_positions.append((self.clock, msg.pose.position.x,
                                    msg.pose.position.y))

    def on_scan(self, msg):
        super().on_scan(msg)
        if self.cart is None or self.truth is None or not msg.ranges:
            return
        p = self.truth.pose.position
        q = self.truth.pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y),
                         1 - 2 * (q.y * q.y + q.z * q.z))
        cx, cy = self.cart.pose.position.x, self.cart.pose.position.y
        lx, ly = p.x + 0.211 * math.cos(yaw), p.y + 0.211 * math.sin(yaw)
        angle = math.atan2(cy - ly, cx - lx) - yaw
        angle = math.atan2(math.sin(angle), math.cos(angle))
        if not msg.angle_min <= angle <= msg.angle_max:
            return
        index = round((angle - msg.angle_min) / msg.angle_increment)
        if not 0 <= index < len(msg.ranges):
            return
        measured = float(msg.ranges[index])
        expected = math.dist((lx, ly), (cx, cy))
        if math.isfinite(measured) and abs(measured - expected) < 0.65:
            self.scan_hits.append((self.clock, cx, cy, measured, expected))

    def on_costmap(self, msg):
        if self.cart is None or not msg.info.width:
            return
        x, y = self.cart.pose.position.x, self.cart.pose.position.y
        ox, oy = msg.info.origin.position.x, msg.info.origin.position.y
        col = int((x - ox) / msg.info.resolution)
        row = int((y - oy) / msg.info.resolution)
        if 0 <= col < msg.info.width and 0 <= row < msg.info.height:
            radius = max(1, int(0.25 / msg.info.resolution))
            cost = max((msg.data[yy * msg.info.width + xx]
                        for yy in range(max(0, row - radius),
                                        min(msg.info.height, row + radius + 1))
                        for xx in range(max(0, col - radius),
                                        min(msg.info.width, col + radius + 1))),
                       default=-1)
            if cost >= 65:
                self.costmap_hits.append((self.clock, x, y, cost))

    def on_path(self, msg):
        super().on_path(msg)
        path = [(pose.pose.position.x, pose.pose.position.y)
                for pose in msg.poses]
        self.paths_xy.append(path)
        if self.cart is not None and path:
            xy = (self.cart.pose.position.x, self.cart.pose.position.y)
            self.path_clearances.append((self.clock, min(
                math.dist(point, xy) for point in path)))


def spread(samples):
    if not samples:
        return 0.0
    return max(item[1] for item in samples) - min(item[1] for item in samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rclpy.init()
    probe = DynamicProbe()
    report = {"checks": {}, "error": None, "passed": False}
    required = {"cart_moves", "scan_detects_cart", "costmap_marks_cart",
                "path_replanned", "goal_succeeded"}
    try:
        probe.until(lambda: probe.clock > 0 and probe.truth is not None and
                    probe.cart is not None and
                    probe.scan_count > 0 and probe.client.server_is_ready(),
                    120.0, "moving-cart inputs")
        for name in ("map_server", "amcl", "planner_server",
                     "controller_server", "collision_monitor", "bt_navigator"):
            probe.wait_active(name)
        goal = (1.8, -1.35, 0.0)
        start_truth = (probe.truth.pose.position.x, probe.truth.pose.position.y)
        start_sim, start_wall = probe.clock, time.monotonic()
        handle, future = probe.send(goal)
        if handle is None:
            raise RuntimeError("moving-cart goal rejected")
        probe.until(future.done, 260.0, "moving-cart mission",
                    sim_timeout_s=120.0)
        result = future.result()
        end_truth = (probe.truth.pose.position.x, probe.truth.pose.position.y)
        distinct_paths = {tuple((round(x, 1), round(y, 1)) for x, y in path[::5])
                          for path in probe.paths_xy if len(path) > 5}
        report.update({
            "goal": goal, "start_truth_xy": start_truth,
            "end_truth_xy": end_truth, "nav2_status": result.status,
            "nav2_error_code": result.result.error_code,
            "goal_error_m": math.dist(end_truth, goal[:2]),
            "elapsed_sim_s": probe.clock - start_sim,
            "elapsed_wall_s": time.monotonic() - start_wall,
            "cart_samples": len(probe.cart_positions),
            "cart_motion_x_m": spread(probe.cart_positions),
            "scan_cart_hits": probe.scan_hits[:30],
            "costmap_cart_hits": probe.costmap_hits[:30],
            "path_messages": len(probe.paths_xy),
            "distinct_paths": len(distinct_paths),
            "path_clearances_m": probe.path_clearances[:50],
        })
        report["checks"] = {
            "cart_moves": report["cart_motion_x_m"] > 0.8,
            "scan_detects_cart": spread(probe.scan_hits) > 0.5,
            "costmap_marks_cart": spread(probe.costmap_hits) > 0.5,
            # Cart half-width 0.225 m plus RevF1 half-width 0.2775 m
            # gives about 0.50 m combined lateral clearance. Require a
            # later plan to clear that envelope with another 0.15 m margin.
            "path_replanned": (len(distinct_paths) >= 2 and
                               any(before[1] < 0.50 and after[1] > 0.65
                                   for i, before in enumerate(probe.path_clearances)
                                   for after in probe.path_clearances[i + 1:])),
            "goal_succeeded": (result.status == GoalStatus.STATUS_SUCCEEDED and
                               report["goal_error_m"] < 0.35 and
                               math.dist(start_truth, end_truth) > 1.5),
        }
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        report.setdefault("cart_samples", len(probe.cart_positions))
        report.setdefault("cart_motion_x_m", spread(probe.cart_positions))
        report.setdefault("scan_cart_hits", probe.scan_hits[:30])
        report.setdefault("costmap_cart_hits", probe.costmap_hits[:30])
        report.setdefault("path_messages", len(probe.paths_xy))
        report.setdefault("path_clearances_m", probe.path_clearances[:50])
        report.setdefault("end_truth_xy", [probe.truth.pose.position.x,
                                           probe.truth.pose.position.y]
                          if probe.truth else None)
        if "start_sim" in locals():
            report.setdefault("elapsed_sim_s", probe.clock - start_sim)
            report.setdefault("elapsed_wall_s", time.monotonic() - start_wall)
        report["passed"] = (report["error"] is None and
                            set(report["checks"]) == required and
                            all(report["checks"].values()))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n",
                               encoding="utf-8")
        print("MOVING_REPORT " + json.dumps(report), flush=True)
        probe.node.destroy_node()
        rclpy.try_shutdown()
    if not report["passed"]:
        raise RuntimeError("moving-cart validation incomplete or failed")


if __name__ == "__main__":
    main()
