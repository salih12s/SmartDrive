"""Run ten recorded multi-metre Nav2 missions against the Isaac factory."""
import argparse
import json
import math
import time
from pathlib import Path

import rclpy
from action_msgs.msg import GoalStatus

from nav_test import Probe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-dir", type=Path, required=True)
    parser.add_argument("--missions", type=int, default=10)
    parser.add_argument("--wall-timeout-s", type=float, default=180.0)
    parser.add_argument("--sim-timeout-s", type=float, default=85.0)
    parser.add_argument("--lane-y", type=float, default=-2.15)
    parser.add_argument("--extent", type=float, default=1.5)
    args = parser.parse_args()
    if args.missions < 10:
        parser.error("acceptance requires at least ten attempts")
    args.report_dir.mkdir(parents=True, exist_ok=True)
    rclpy.init()
    probe = Probe()
    report = {"required_missions": args.missions, "missions": [],
              "error": None, "passed": False}
    try:
        probe.until(lambda: probe.clock > 0 and probe.truth is not None and
                    probe.filtered is not None and
                    probe.scan_count > 0 and
                    ("map", "odom") in probe.frames and
                    ("odom", "base_link") in probe.frames and
                    probe.client.server_is_ready(),
                    120.0, "saved-map navigation startup")
        for name in ("map_server", "amcl", "planner_server",
                     "controller_server", "collision_monitor", "bt_navigator"):
            probe.wait_active(name)
        # The mapping survey verified the east approach into the lower aisle.
        # Start there, then alternate between both ends of the same aisle.
        east = (args.extent, args.lane_y, 0.0)
        west = (-args.extent, args.lane_y, math.pi)
        targets = [west, east] if probe.truth.pose.position.x > 0.3 else [east, west]
        for index in range(args.missions):
            target = targets[index % 2]
            start_xy = (probe.truth.pose.position.x, probe.truth.pose.position.y)
            start_sim = probe.clock
            start_wall = time.monotonic()
            path_start = len(probe.truth_path)
            mission = {"index": index + 1, "target": target,
                       "start_truth_xy": start_xy,
                       "expected_straight_distance_m":
                           math.dist(start_xy, target[:2]),
                       "passed": False}
            handle = future = None
            try:
                handle, future = probe.send(target)
                mission["accepted"] = handle is not None
                if handle is not None:
                    probe.until(future.done, args.wall_timeout_s,
                                f"mission {index + 1}",
                                sim_timeout_s=args.sim_timeout_s)
                    result = future.result()
                    mission["status"] = result.status
                    mission["nav2_error_code"] = result.result.error_code
                else:
                    mission["status"] = None
                actual_xy = (probe.truth.pose.position.x,
                             probe.truth.pose.position.y)
                path = probe.truth_path[path_start:]
                mission.update({
                    "end_truth_xy": actual_xy,
                    "goal_error_m": math.dist(actual_xy, target[:2]),
                    "truth_displacement_m": math.dist(start_xy, actual_xy),
                    "truth_path_m": sum(math.dist(a[1:], b[1:])
                                        for a, b in zip(path, path[1:])),
                    "elapsed_sim_s": probe.clock - start_sim,
                    "elapsed_wall_s": time.monotonic() - start_wall,
                })
                mission["passed"] = (
                    mission["status"] == GoalStatus.STATUS_SUCCEEDED and
                    probe.amcl is not None and
                    mission["goal_error_m"] < 0.35 and
                    mission["truth_displacement_m"] > 1.5 and
                    mission["truth_path_m"] > 1.5)
            except Exception as exc:
                mission["error"] = f"{type(exc).__name__}: {exc}"
                if handle is not None:
                    cancel = handle.cancel_goal_async()
                    try:
                        probe.until(cancel.done, 10.0, "timeout cancellation")
                        if future is not None:
                            probe.until(future.done, 15.0,
                                        "cancelled mission result")
                        mission["cancel_status"] = (
                            future.result().status if future and future.done()
                            else None)
                    except TimeoutError:
                        mission["cancel_incomplete"] = True
            finally:
                if probe.truth is not None:
                    end_xy = (probe.truth.pose.position.x,
                              probe.truth.pose.position.y)
                    mission.setdefault("end_truth_xy", end_xy)
                    mission.setdefault("goal_error_m", math.dist(end_xy, target[:2]))
                    mission.setdefault("truth_displacement_m",
                                       math.dist(start_xy, end_xy))
                path = probe.truth_path[path_start:]
                mission.setdefault("truth_path_m", sum(
                    math.dist(a[1:], b[1:]) for a, b in zip(path, path[1:])))
                mission.setdefault("elapsed_sim_s", probe.clock - start_sim)
                mission.setdefault("elapsed_wall_s", time.monotonic() - start_wall)
                (args.report_dir / f"mission-{index + 1:02d}.json").write_text(
                    json.dumps(mission, indent=2) + "\n", encoding="utf-8")
                report["missions"].append(mission)
                print("MISSION " + json.dumps(mission), flush=True)
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        report["passed"] = (report["error"] is None and
                            len(report["missions"]) == args.missions and
                            all(item["passed"] for item in report["missions"]))
        (args.report_dir / "summary.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("REPEAT_REPORT " + json.dumps(report), flush=True)
        probe.node.destroy_node()
        rclpy.try_shutdown()
    if not report["passed"]:
        raise RuntimeError("Isaac ten-mission validation incomplete or failed")


if __name__ == "__main__":
    main()
