"""Summarize recorded states and positive commanded mechanical work."""

import math

import numpy as np

from ..study import FAMILY
from .model import DISTANCE, DT, G, P, control, sizing


def evaluate(path, gross, direction):
    cfg = control(gross, direction)
    spec = sizing(gross)
    d = np.loadtxt(path, delimiter=",", skiprows=1)
    if d.shape != (math.ceil(cfg["end_s"] / DT) - 1, 23) or not np.isfinite(d).all():
        raise ValueError(f"Missing or invalid Gazebo samples in {path}")
    (
        t,
        ref,
        x,
        y,
        z,
        yaw,
        vx,
        rx,
        ry,
        rz,
        roll,
        pitch,
        rack_yaw,
        lift,
        force,
        torque,
        drive_w,
        lift_w,
        odom,
    ) = d[:, :19].T
    if not np.allclose(t, np.arange(2, len(t) + 2) * DT, atol=1e-8, rtol=0):
        raise ValueError("Unexpected sample times")
    start, brake, down = (cfg[k] for k in ("drive_start_s", "brake_start_s", "down_start_s"))
    travel = (t >= start) & (t < down)
    cruise = (t >= brake - 1) & (t < brake)
    brake_idx = np.searchsorted(t, brake)
    hold = (t >= down - 0.1) & (t < down)
    # Transmitted joint loads exclude the wheels' own weight. Flat floor assumption.
    loads = d[:, 19:] + P["wheel_kg"] * G
    cruise_loads = loads[cruise].mean(axis=0)
    delta = np.hypot(rx - x, ry - y)
    # Lowest of the four outer rack corners for the measured roll and pitch.
    half_l, half_b = (v / 2000 for v in FAMILY["M"]["carrier_mm"])
    bottom = rz - half_l * abs(np.sin(pitch)) - half_b * abs(np.cos(pitch) * np.sin(roll))
    lift_rpm = abs(np.diff(lift)).max() / DT * 60000 * P["lift_ratio"] / P["lead_mm"]
    position_error = math.hypot(rx[-1] - direction * DISTANCE, ry[-1])
    efficiency = P["gear_efficiency"] * P["motor_and_driver_efficiency"]
    pack_w = P["auxiliary_w"] + (drive_w + lift_w / P["screw_efficiency"]) / efficiency
    checks = {
        "lifted": bottom[travel].min() > 0.02,
        "lift_speed": lift_rpm <= P["rated_motor_rpm"],
        "chassis_height": np.ptp(z) < 0.005,
        "reference_travel": abs(ref.sum() * DT - direction * DISTANCE) < 0.001,
        "set_down": abs(rz[-1]) < 0.001 and abs(lift[-1]) < 0.001,
        "stopped_before_lowering": abs(vx[hold]).max() < 0.005,
        "rack_follows": delta[travel].max() < 0.005
        and abs(rack_yaw[travel] - yaw[travel]).max() < 0.01,
        "placement": position_error < 0.01,
        "speed": abs(vx[cruise].mean() - direction * P["speed_m_s"]) < 0.01,
        "wheel_loads": loads[travel].min() > 0
        and math.isclose(cruise_loads.sum(), spec["total_kg"] * G, rel_tol=0.01),
        "force_balance": math.isclose(force[cruise].mean(), spec["lift_static_n"], rel_tol=0.01),
        "torque_balance": math.isclose(torque[travel].max(), spec["flat_nm"], rel_tol=0.03),
    }
    stats = {
        "travel_m": direction * (x[-1] - x[0]),
        "braking_m": direction * (x[hold].mean() - x[brake_idx]),
        "min_clearance_mm": 1000 * bottom[travel].min(),
        "rack_xy_slip_mm": 1000 * delta[travel].max(),
        "placement_error_mm": position_error * 1000,
        "wheel_odom_error_mm": 1000 * abs(odom[-1] - x[-1]),
        "peak_wheel_nm": torque[travel].max(),
        "min_wheel_n": loads[travel].min(),
        "max_wheel_n": loads[travel].max(),
        "peak_lift_n": force.max(),
        "peak_lift_motor_rpm": lift_rpm,
        "drive_positive_j": drive_w.sum() * DT,
        "lift_positive_j": lift_w.sum() * DT,
        "estimated_pack_wh": pack_w.sum() * DT / 3600,
        "estimated_peak_pack_w": pack_w.max(),
    }
    return {
        **{key: round(float(value), 5) for key, value in stats.items()},
        "cruise_wheel_n": cruise_loads.round(2).tolist(),
        "passed": all(checks.values()),
        "failed": [key for key, passed in checks.items() if not passed],
    }
