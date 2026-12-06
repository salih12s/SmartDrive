"""Exercise a running headless SmartDrive sensor-fusion simulation and record evidence."""

import argparse
from copy import deepcopy
import csv
from dataclasses import asdict
import json
import math
from pathlib import Path
from statistics import fmean, median, pstdev
import subprocess
from time import monotonic

from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
import rclpy
from rcl_interfaces.msg import ParameterType
from rcl_interfaces.srv import GetParameters
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Imu, LaserScan
from tf2_msgs.msg import TFMessage

from odometry_metrics import Sample, Series, compare, wrap

WHEEL_TOPIC = "/odometry/wheel"
IMU_TOPIC = "/imu/data"
FILTERED_TOPIC = "/odometry/filtered"
TRUTH_TOPIC = "/ground_truth/odometry"
TRACK = 0.420
SLIP_LOAD_N = 35


def seconds(stamp):
    return stamp.sec + stamp.nanosec / 1e9


def yaw(quaternion):
    x, y, z, w = quaternion.x, quaternion.y, quaternion.z, quaternion.w
    if not math.isclose(sum(value * value for value in (x, y, z, w)), 1.0, abs_tol=.015):
        raise ValueError("Non-unit or invalid orientation quaternion")
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def odometry(msg):
    p, q = msg.pose.pose.position, msg.pose.pose.orientation
    twist = msg.twist.twist
    return Sample(seconds(msg.header.stamp), p.x, p.y, yaw(q), twist.linear.x, twist.angular.z)


def finite(values):
    return all(math.isfinite(value) for value in values)


def hz(stamps):
    if len(stamps) < 2 or stamps[-1] <= stamps[0]:
        return 0.0
    return (len(stamps) - 1) / (stamps[-1] - stamps[0])


def csv_rows(path, rows):
    if rows:
        with path.open("w", newline="", encoding="utf-8") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def tilted_encoder(msg, previous, right_gain):
    """Build correlated pose and twist from a controlled right-wheel scale error."""
    actual = odometry(msg)
    left = actual.vx - actual.wz * TRACK / 2
    right = right_gain * (actual.vx + actual.wz * TRACK / 2)
    vx, wz = (left + right) / 2, (right - left) / TRACK
    prior = previous if previous is not None else actual
    dt = actual.stamp - prior.stamp
    middle = prior.yaw + wz * dt / 2
    measured = Sample(actual.stamp, prior.x + vx * dt * math.cos(middle),
                      prior.y + vx * dt * math.sin(middle), wrap(prior.yaw + wz * dt), vx, wz)
    output = deepcopy(msg)
    output.pose.pose.position.x, output.pose.pose.position.y = measured.x, measured.y
    q = output.pose.pose.orientation
    q.x = q.y = 0.0
    q.z, q.w = math.sin(measured.yaw / 2), math.cos(measured.yaw / 2)
    output.twist.twist.linear.x, output.twist.twist.angular.z = vx, wz
    return output, measured


class Validation(Node):
    def __init__(self, profile):
        super().__init__("smartdrive_fusion_validation")
        self.profile = profile
        self.clock = None
        self.last_clock = None
        self.clock_reversals = 0
        self.odom = {name: [] for name in ("wheel", "filtered", "truth", "validation_wheel")}
        self.imu = []
        self.scan = []
        self.relay_imu = []
        self.covariance = {}
        self.filtered_variance = []
        self.frames = {}
        self.static_edges = set()
        self.odom_tf = []
        self.invalid = []
        self.future_stamp = 0.0
        self.cut_inputs = False
        self.wheel_gain = 1.0
        self.synthetic_encoder = None
        self.windows = {}
        self.checks = {}
        self.command = self.create_publisher(TwistStamped, "/cmd_vel", 10)
        if profile == "faults":
            self.wheel_relay = self.create_publisher(Odometry, "/validation/wheel", 10)
            self.imu_relay = self.create_publisher(Imu, "/validation/imu", qos_profile_sensor_data)
        self.create_subscription(Clock, "/clock", self.clock_callback, qos_profile_sensor_data)
        self.create_subscription(Odometry, WHEEL_TOPIC, self.wheel_callback, 30)
        self.create_subscription(Odometry, FILTERED_TOPIC, self.filtered_callback, 30)
        self.create_subscription(Odometry, TRUTH_TOPIC, self.truth_callback, 30)
        self.create_subscription(Imu, IMU_TOPIC, self.imu_callback, qos_profile_sensor_data)
        self.create_subscription(LaserScan, "/scan", self.scan_callback, qos_profile_sensor_data)
        self.create_subscription(TFMessage, "/tf", self.tf_callback, 50)
        static = QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(TFMessage, "/tf_static", self.tf_static_callback, static)

    @property
    def now(self):
        return seconds(self.clock) if self.clock is not None else 0.0

    def clock_callback(self, msg):
        if self.last_clock is not None and seconds(msg.clock) < self.last_clock:
            self.clock_reversals += 1
        self.clock = msg.clock
        self.last_clock = seconds(msg.clock)

    def check(self, name, condition, detail):
        self.checks[name] = {"result": "PASS" if condition else "FAIL", "detail": detail}

    def note_stamp(self, stamp):
        if self.clock is not None:
            self.future_stamp = max(self.future_stamp, stamp - self.now)

    def take_odom(self, key, msg):
        record = odometry(msg)
        self.frames[key] = (msg.header.frame_id, msg.child_frame_id)
        if not finite(asdict(record).values()) or not finite(msg.pose.covariance + msg.twist.covariance):
            self.invalid.append(f"{key} has nonfinite odometry at {record.stamp}")
        self.note_stamp(record.stamp)
        self.odom[key].append(record)

    def wheel_callback(self, msg):
        self.take_odom("wheel", msg)
        self.covariance.setdefault("wheel_twist", list(msg.twist.covariance)[0::7])
        if self.profile != "faults" or self.cut_inputs:
            return
        if self.wheel_gain != 1.0:
            msg, self.synthetic_encoder = tilted_encoder(msg, self.synthetic_encoder, self.wheel_gain)
        self.take_odom("validation_wheel", msg)
        self.wheel_relay.publish(msg)

    def filtered_callback(self, msg):
        self.take_odom("filtered", msg)
        self.filtered_variance.append((seconds(msg.header.stamp), msg.pose.covariance[0]))
        self.covariance["filtered_pose"] = list(msg.pose.covariance)[0::7]

    def truth_callback(self, msg):
        self.take_odom("truth", msg)

    def imu_callback(self, msg):
        when = seconds(msg.header.stamp)
        angular = msg.angular_velocity
        accel = msg.linear_acceleration
        values = (when, yaw(msg.orientation), angular.x, angular.y, angular.z,
                  accel.x, accel.y, accel.z)
        if not finite((*values, *msg.orientation_covariance, *msg.angular_velocity_covariance,
                       *msg.linear_acceleration_covariance)):
            self.invalid.append(f"imu has nonfinite data at {when}")
        self.note_stamp(when)
        columns = ("stamp", "yaw_rad", "wx", "wy", "wz", "ax", "ay", "az")
        self.imu.append(dict(zip(columns, values)))
        self.frames["imu"] = msg.header.frame_id
        self.covariance.setdefault("imu_gyro", list(msg.angular_velocity_covariance)[0::4])
        self.covariance.setdefault("imu_accel", list(msg.linear_acceleration_covariance)[0::4])
        self.covariance.setdefault("imu_orientation", list(msg.orientation_covariance)[0::4])
        if self.profile == "faults" and not self.cut_inputs:
            self.relay_imu.append(when)
            self.imu_relay.publish(msg)

    def scan_callback(self, msg):
        when = seconds(msg.header.stamp)
        self.note_stamp(when)
        self.frames["scan"] = msg.header.frame_id
        if (not msg.ranges or not finite((msg.angle_min, msg.angle_increment, msg.range_min, msg.range_max))
                or msg.angle_increment <= 0 or any(math.isnan(value) for value in msg.ranges)):
            self.invalid.append(f"invalid scan at {when}")
            return

        def beam(angle):
            i = round((angle - msg.angle_min) / msg.angle_increment)
            return msg.ranges[i] if 0 <= i < len(msg.ranges) else math.inf

        self.scan.append({"stamp": when, "beams": len(msg.ranges), "front_m": beam(0),
                          "left_m": beam(math.pi / 2), "min_m": msg.range_min,
                          "max_m": msg.range_max, "angular_step_rad": msg.angle_increment})

    def tf_callback(self, msg):
        for transform in msg.transforms:
            if (transform.header.frame_id, transform.child_frame_id) == ("odom", "base_link"):
                p, q = transform.transform.translation, transform.transform.rotation
                self.odom_tf.append(Sample(seconds(transform.header.stamp), p.x, p.y, yaw(q)))

    def tf_static_callback(self, msg):
        self.static_edges.update((t.header.frame_id, t.child_frame_id) for t in msg.transforms)

    def send(self, v, omega):
        msg = TwistStamped()
        msg.header.stamp = self.clock
        msg.header.frame_id = "base_link"
        msg.twist.linear.x = float(v)
        msg.twist.angular.z = float(omega)
        self.command.publish(msg)

    def wait_ready(self):
        until = monotonic() + 65
        while monotonic() < until:
            if (self.now > 0 and self.imu and self.scan and self.command.get_subscription_count()
                    and all(self.odom[key] for key in ("truth", "wheel", "filtered"))):
                return
            rclpy.spin_once(self, timeout_sec=.1)
        raise RuntimeError(f"Missing topics. samples={ {k: len(v) for k, v in self.odom.items()} }, "
                           f"imu={len(self.imu)}, scan={len(self.scan)}, clock={self.now}")

    def drive(self, duration, v=0.0, omega=0.0):
        end = self.now + duration
        deadline = monotonic() + max(22, duration * 9)
        next_command = self.now
        while self.now < end and monotonic() < deadline:
            if self.now >= next_command:
                self.send(v, omega)
                next_command = self.now + .08
            rclpy.spin_once(self, timeout_sec=.02)
        if self.now < end:
            raise RuntimeError("Simulation clock did not advance through the motion window")

    def trajectory(self, name, segments):
        print(f"{self.profile}: {name}", flush=True)
        start = self.now
        for duration, v, omega in segments:
            self.drive(duration, v, omega)
        self.drive(.65)
        self.windows[name] = (start, self.now)

    def publish_wrench_request(self, action, message_type, request):
        topic = f"/world/smartdrive_world/wrench/{action}"
        command = ["gz", "topic", "-t", topic, "-m", message_type, "-p", request]
        with subprocess.Popen(command) as process:
            deadline = monotonic() + 8
            next_command = self.now
            while process.poll() is None:
                if monotonic() >= deadline:
                    process.kill()
                    raise subprocess.TimeoutExpired(command, 8)
                if self.now >= next_command:
                    self.send(0.0, 0.0)
                    next_command = self.now + .08
                rclpy.spin_once(self, timeout_sec=.02)
            if process.returncode != 0:
                raise subprocess.CalledProcessError(process.returncode, command)

    def drive_under_load(self):
        entity = 'name: "smartdrive", type: MODEL'
        wrench = f"entity: {{{entity}}}, wrench: {{force: {{x: {-SLIP_LOAD_N}}}}}"
        self.publish_wrench_request("persistent", "gz.msgs.EntityWrench", wrench)
        try:
            self.trajectory("low_grip", [(5, .28, 0)])
        finally:
            self.publish_wrench_request("clear", "gz.msgs.Entity", entity)

    def exercise(self):
        self.wait_ready()
        start = self.now
        self.drive(3)
        self.windows["stationary"] = (start, self.now)
        if self.profile == "nominal":
            self.trajectory("forward", [(3, .25, 0)])
            self.trajectory("reverse", [(3, -.25, 0)])
            self.trajectory("spin", [(2 * math.pi / .75, 0, .75)])
            self.trajectory("square", [(2.8, .24, 0), (.55, 0, 0),
                                       (math.pi / 2 / .8, 0, .8), (.9, 0, 0)] * 4)
            self.trajectory("circle", [(2 * math.pi / .72, .23, .72)])
        elif self.profile == "noise_bias":
            self.trajectory("bias_straight", [(6, .23, 0)])
        elif self.profile == "slip":
            self.drive_under_load()
        else:
            self.wheel_gain = 1.18
            self.trajectory("encoder_error", [(5.5, .24, .27)])
            self.wheel_gain = 1.0
            self.drive(.5)
            start = self.now
            self.drive(1.1, .22, .35)
            self.cut_inputs = True
            self.cut_start = self.now
            self.drive(1.1, .22, -.40)
            self.cut_end = self.now
            self.cut_inputs = False
            self.drive(1.3, .22, -.40)
            self.drive(.8)
            self.windows["outage_recovery"] = (start, self.now)
        self.drive(.30)

    def publishers(self, topic):
        return [
            {"node": endpoint.node_name, "reliability": endpoint.qos_profile.reliability.name,
             "durability": endpoint.qos_profile.durability.name,
             "depth": endpoint.qos_profile.depth}
            for endpoint in self.get_publishers_info_by_topic(topic)
        ]

    def boolean_parameter(self, node, name):
        client = self.create_client(GetParameters, f"/{node}/get_parameters")
        try:
            if not client.wait_for_service(timeout_sec=4):
                raise RuntimeError(f"Missing parameter service for {node}")
            future = client.call_async(GetParameters.Request(names=[name]))
            rclpy.spin_until_future_complete(self, future, timeout_sec=4)
            if not future.done() or future.result() is None:
                raise RuntimeError(f"No parameter response for {node}.{name}")
            value, = future.result().values
            if value.type != ParameterType.PARAMETER_BOOL:
                raise RuntimeError(f"{node}.{name} is not a boolean parameter")
            return value.bool_value
        finally:
            self.destroy_client(client)

    def validate_topics(self, expected_bias, expected_sigma):
        imu_stamps = [row["stamp"] for row in self.imu]
        scan_stamps = [row["stamp"] for row in self.scan]
        timestamps = {"imu": imu_stamps, "scan": scan_stamps}
        timestamps.update({key: [sample.stamp for sample in self.odom[key]]
                           for key in ("wheel", "filtered", "truth")})
        rates = {key: hz(stamps) for key, stamps in timestamps.items()}
        self.check("sensor_and_odometry_rates", 8.5 <= rates["scan"] <= 11 and
                   all(44 <= rates[key] <= 55 for key in ("imu", "wheel", "filtered", "truth")), rates)
        self.check("timestamps_and_finite_values", self.clock_reversals == 0 and not self.invalid
                   and self.future_stamp <= .2 and all(stamps and stamps[0] > 0 and
                       all(a < b for a, b in zip(stamps, stamps[1:]))
                       for stamps in timestamps.values()),
                   {"nonfinite": self.invalid, "max_future_s": self.future_stamp,
                    "clock_reversals": self.clock_reversals,
                    "strict": {name: all(a < b for a, b in zip(values, values[1:]))
                               for name, values in timestamps.items()}})
        expected_frames = {"wheel": ("odom", "base_link"), "filtered": ("odom", "base_link"),
                           "imu": "imu_link", "scan": "laser_link"}
        self.check("message_frames", all(self.frames.get(key) == frame for key, frame
                                        in expected_frames.items()), self.frames)
        publisher_names = sorted(row["node"] for row in self.publishers("/tf"))
        tf_nodes = {"ekf_filter_node", "robot_state_publisher"}
        wheel_tf = self.boolean_parameter("drive", "enable_odom_tf")
        ekf_tf = self.boolean_parameter("ekf_filter_node", "publish_tf")
        filtered = {sample.stamp: sample for sample in self.odom["filtered"]}
        odom_tf_in_window = [sample for sample in self.odom_tf
                             if self.odom["filtered"][0].stamp <= sample.stamp <= self.odom["filtered"][-1].stamp]
        matching = sum(sample.stamp in filtered and
                       math.hypot(sample.x - filtered[sample.stamp].x,
                                  sample.y - filtered[sample.stamp].y) < 1e-8 and
                       abs(wrap(sample.yaw - filtered[sample.stamp].yaw)) < 1e-8
                       for sample in odom_tf_in_window)
        edges = {("base_link", "imu_link"), ("base_link", "lidar_mount_link"),
                 ("lidar_mount_link", "laser_link")}
        self.check("single_odom_tf_authority", not wheel_tf and ekf_tf and matching > 10 and
                   matching == len(odom_tf_in_window) and
                   len({sample.stamp for sample in odom_tf_in_window}) == matching and
                   tf_nodes <= set(publisher_names) <= (tf_nodes | {"drive"}) and edges <= self.static_edges
                   and ("odom", "base_link") not in self.static_edges,
                   {"odom_base_messages": len(odom_tf_in_window), "matching_ekf_pose": matching,
                    "tf_publishers": publisher_names, "wheel_tf_enabled": wheel_tf, "ekf_tf_enabled": ekf_tf,
                    "static_edges": sorted(self.static_edges)})
        qos = {topic: self.publishers(topic) for topic in
               ("/scan", IMU_TOPIC, WHEEL_TOPIC, FILTERED_TOPIC, TRUTH_TOPIC, "/clock")}
        self.check("qos", all(qos[topic] and qos[topic][0]["reliability"] == "BEST_EFFORT"
                              for topic in ("/scan", IMU_TOPIC))
                   and all(qos[topic] and qos[topic][0]["reliability"] == "RELIABLE"
                           for topic in (WHEEL_TOPIC, FILTERED_TOPIC)), qos)
        truth_subscribers = sorted(e.node_name for e in self.get_subscriptions_info_by_topic(TRUTH_TOPIC))
        self.check("reference_is_evaluation_only", truth_subscribers == [self.get_name()], truth_subscribers)
        gyro = self.covariance["imu_gyro"]
        accel = self.covariance["imu_accel"]
        self.check("covariance", all(math.isclose(val, expected_sigma ** 2, rel_tol=.02)
                                     for val in gyro) and all(.0015 < val < .0017 for val in accel)
                   and self.covariance["wheel_twist"] == [.0025, .01, 1.0, 1.0, 1.0, .04]
                   and all(val > 0 for val in self.covariance["filtered_pose"]), self.covariance)

        start, end = self.windows["stationary"]
        scans = [row for row in self.scan if start <= row["stamp"] <= end]
        imu = [row for row in self.imu if start <= row["stamp"] <= end]
        s = max(.008, expected_sigma * .7)
        gyro_mean, gyro_std = fmean(row["wz"] for row in imu), pstdev(row["wz"] for row in imu)
        self.check("imu_rest_noise_and_bias", abs(gyro_mean - expected_bias) <= max(.012, s)
                   and .5 * expected_sigma < gyro_std < 1.8 * expected_sigma
                   and abs(fmean(row["az"] for row in imu) - 9.81) < .4,
                   {"gyro_mean_rad_s": gyro_mean, "gyro_stddev_rad_s": gyro_std,
                    "az_mean_m_s2": fmean(row["az"] for row in imu), "samples": len(imu)})
        front, left = (median(row[key] for row in scans) for key in ("front_m", "left_m"))
        self.check("static_lidar_targets", len(scans) >= 18 and
                   all(row["beams"] == 720 and .11 < row["min_m"] < .13 and
                       11.9 < row["max_m"] < 12.1 for row in scans)
                   and abs(front - 3.125) < .065 and abs(left - 2.9) < .065,
                   {"front_m": front if math.isfinite(front) else None,
                    "left_m": left if math.isfinite(left) else None, "front_expected_m": 3.125,
                    "left_expected_m": 2.9, "samples": len(scans)})

    def validate_motion(self, aligned):
        for name, rows in aligned.items():
            if name == "stationary":
                continue
            truth = [row["truth"] for row in rows]
            end = truth[-1]
            path = sum(math.hypot(b.x - a.x, b.y - a.y) for a, b in zip(truth, truth[1:]))
            heading = sum(wrap(b.yaw - a.yaw) for a, b in zip(truth, truth[1:]))
            detail = {"end_x_m": end.x, "end_y_m": end.y, "path_m": path, "net_yaw_rad": heading}
            if name == "forward":
                passed = end.x > .60 and abs(end.y) < .12
            elif name == "reverse":
                passed = end.x < -.60 and abs(end.y) < .12
            elif name == "spin":
                passed = heading > 5.5 and math.hypot(end.x, end.y) < .20
            elif name in ("square", "circle"):
                passed = 5.3 < heading < 7.9 and path > 1.6 and math.hypot(end.x, end.y) < .95
            elif name == "low_grip":
                gaps = [fmean(abs(row["wheel"].vx - row["truth"].vx
                                  + sign * TRACK / 2 * (row["wheel"].wz - row["truth"].wz))
                              for row in rows) for sign in (-1, 1)]
                detail["mean_wheel_ground_velocity_gaps_m_s"] = gaps
                detail["opposing_world_x_force_n"] = -SLIP_LOAD_N
                passed = gaps[0] > .025 and gaps[0] > gaps[1]
            elif name == "encoder_error":
                scale_gap = fmean(abs(row["injected"].wz - row["wheel"].wz) for row in rows)
                detail["mean_injected_yaw_rate_delta_rad_s"] = scale_gap
                passed = scale_gap > .05 and path > .65
            else:
                passed = path > .4
            self.check("motion_" + name, passed, detail)

        if "spin" in aligned:
            start, end = self.windows["spin"]
            truth_series = Series(self.odom["truth"])
            paired = [(sample, truth_series.at(sample["stamp"])) for sample in self.imu
                      if start + .7 <= sample["stamp"] <= end - .8]
            paired = [(sample, truth) for sample, truth in paired if truth is not None]
            gyro_error = fmean(abs(sample["wz"] - truth.wz) for sample, truth in paired)
            initial_imu, initial_truth = paired[0]
            heading_error = fmean(abs(wrap(sample["yaw_rad"] - initial_imu["yaw_rad"]
                                            - truth.yaw + initial_truth.yaw))
                                   for sample, truth in paired)
            self.check("imu_heading_and_spin_rate", gyro_error < .12 and heading_error < .10
                       and fmean(sample["wz"] for sample, _ in paired) > .5,
                       {"gyro_mae_rad_s": gyro_error, "heading_mae_rad": heading_error,
                        "aligned_samples": len(paired)})

        if self.profile == "faults":
            wheel = [s.stamp for s in self.odom["validation_wheel"]]
            imu = self.relay_imu
            a, b = self.cut_start, self.cut_end
            inside = lambda stamp: a + .06 < stamp < b - .06
            counts = [sum(inside(t) for t in stream) for stream in (wheel, imu)]
            output_count = sum(inside(s.stamp) for s in self.odom["filtered"])
            restored = [sum(b + .04 < t < b + .55 for t in stream) for stream in (wheel, imu)]
            after = [s.wz for s in self.odom["filtered"] if b + .65 < s.stamp < b + 1.20]
            before_var = [var for t, var in self.filtered_variance if a - .1 < t < a]
            cut_var = [var for t, var in self.filtered_variance if b - .16 < t < b - .06]
            growth = max(cut_var) - min(before_var) if before_var and cut_var else None
            self.check("sensor_outage_and_recovery", counts == [0, 0] and output_count >= 30
                       and min(restored) >= 10 and after and fmean(after) < -.22
                       and growth is not None and growth > 0,
                       {"outage_s": b - a, "wheel_imu_during_outage": counts,
                        "filtered_during_outage": output_count, "recovered_wheel_imu": restored,
                        "recovered_yaw_rate_rad_s": fmean(after) if after else None,
                        "x_variance_growth_m2": growth})

    def save(self, output, expected_bias, expected_sigma):
        output.mkdir(parents=True, exist_ok=True)
        for name, samples in self.odom.items():
            csv_rows(output / f"{name}.csv", [asdict(sample) for sample in samples])
        csv_rows(output / "imu.csv", self.imu)
        csv_rows(output / "scan_beams.csv", self.scan)
        self.validate_topics(expected_bias, expected_sigma)
        comparisons = {}
        aligned = {}
        rows_csv = []
        for name, (start, end) in self.windows.items():
            estimates = {key: self.odom[key] for key in ("wheel", "filtered")}
            if name == "encoder_error":
                estimates["injected"] = self.odom["validation_wheel"]
            metric, rows = compare(self.odom["truth"], estimates, start, end)
            comparisons[name] = metric
            aligned[name] = rows
            for row in rows:
                for stream, sample in row.items():
                    rows_csv.append({"scenario": name, "stream": stream, **asdict(sample)})
        self.validate_motion(aligned)
        csv_rows(output / "aligned.csv", rows_csv)
        return {"profile": self.profile, "windows_s": self.windows,
                "checks": self.checks, "comparison": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("nominal", "noise_bias", "slip", "faults"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--gyro-bias", type=float, default=0.0)
    parser.add_argument("--gyro-stddev", type=float, default=.01)
    args = parser.parse_args()
    rclpy.init(args=[])
    node = Validation(args.profile)
    summary = {"profile": args.profile, "checks": node.checks}
    try:
        node.exercise()
        summary = node.save(args.output, args.gyro_bias, args.gyro_stddev)
    except (RuntimeError, ValueError, TypeError, AttributeError, KeyError,
            OSError, subprocess.SubprocessError) as exc:
        summary["error"] = str(exc)
    finally:
        if node.clock is not None:
            node.send(0, 0)
        node.destroy_node()
        rclpy.shutdown()
        args.output.mkdir(parents=True, exist_ok=True)
        report = json.dumps(summary, indent=2, allow_nan=False) + "\n"
        (args.output / "results.json").write_text(report, encoding="utf-8")
        print(report, end="")
    return int("error" in summary or any(check["result"] != "PASS"
                                         for check in summary["checks"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
