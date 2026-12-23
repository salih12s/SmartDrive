"""Gazebo ramp, braking and skid-steer tests with a free M-01 rack."""

import json
import math
import subprocess
import xml.etree.ElementTree as ET

import numpy as np

from ..m02.model import DISTANCE, EMPTY, G, P, control, world
from ..study import FAMILY, M01, ROOT

OUT = ROOT / "build/ssdrive_family/m03"
SCENARIOS = {
    "up": (5, 0, 0, (0, 0)),
    "down": (-5, 0, 0, (0, 0)),
    "turn_rigid": (0, 0.4, 0, (0, 0)),
    "turn_open": (0, 0.4, 3, (0, 0)),
    "turn_fast": (0, 0.4, 3, (0, 0), 0.45),
    "turn_fast_offset": (0, 0.4, 3, (0.08, 0.04), 0.45),
    "turn_mid": (0, 0.4, 3, (0, 0), 0.32),
    "turn_mid_offset": (0, 0.4, 3, (0.08, 0.04), 0.32),
    "turn": (0, 0.4, 3, (0, 0), 0.25),
    "turn_offset": (0, 0.4, 3, (0.08, 0.04), 0.25),
}


def inputs(deg, curve, compliance, offset, speed=0.45):
    root = ET.fromstring(world(500, offset, 0.9))
    angle = math.radians(deg)
    # Incline in ground coordinates. Gravity alone is rotated.
    root.find("world/gravity").text = f"{-G * math.sin(angle)} 0 {-G * math.cos(angle)}"
    root.find(".//model[@name='floor']//box/size").text = "20 20 0.1"
    if compliance:
        for i in range(4):
            friction = root.find(f".//link[@name='wheel{i}']/collision/surface/friction/ode")
            ET.SubElement(friction, "fdir1").text = "0 0 1"
        plugin = ET.SubElement(
            root.find(".//model[@name='m02']"),
            "plugin",
            name="gz::sim::systems::WheelSlip",
            filename="gz-sim-wheel-slip-system",
        )
        for i in range(4):
            wheel = ET.SubElement(plugin, "wheel", link_name=f"wheel{i}")
            ET.SubElement(wheel, "slip_compliance_lateral").text = str(compliance)
            ET.SubElement(wheel, "slip_compliance_longitudinal").text = "0"
            ET.SubElement(wheel, "wheel_normal_force").text = str((EMPTY + 500) * G / 4)
            ET.SubElement(wheel, "wheel_radius").text = str(M01["wheel_diameter_mm"] / 2000)
    cfg = dict(
        control(500, speed=speed if curve else None),
        grade_rad=angle,
        curvature=curve,
        track_m=M01["track_mm"] / 1000,
        empty_kg=EMPTY,
        gravity=G,
        yaw_feedback=bool(compliance),
    )
    return ET.tostring(root, encoding="unicode"), cfg


def measure(path, cfg):
    data = np.loadtxt(path, delimiter=",", skiprows=1)
    dt = cfg["dt"]
    expected = math.ceil(cfg["end_s"] / dt) - 1
    if data.shape != (expected, 23) or not np.isfinite(data).all():
        raise ValueError("Incomplete or non-finite trace")
    t = data[:, 0]
    if not np.allclose(t, dt * np.arange(2, expected + 2), rtol=0, atol=1e-7):
        raise ValueError("Unexpected simulation time step")
    run = (t >= cfg["drive_start_s"]) & (t < cfg["down_start_s"])
    a = data[run]
    # Minimum across the outer corners, including tilt.
    half_l, half_w = (d / 2000 for d in FAMILY["M"]["carrier_mm"])
    floor = (
        a[:, 9] - half_l * abs(np.sin(a[:, 11])) - half_w * abs(np.cos(a[:, 11]) * np.sin(a[:, 10]))
    )
    xy = a[:, 2:4]
    angles = np.unwrap(a[:, 5])
    loads = a[:, 19:] + P["wheel_kg"] * G * math.cos(cfg["grade_rad"])
    brake = np.searchsorted(a[:, 0], cfg["brake_start_s"])

    def length(p):
        return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())

    # Vertical reactions at the four wheel centres. Report CoP distance to support boundary.
    x, y = M01["wheelbase_mm"] / 2, M01["track_mm"] / 2
    if np.any(loads.sum(axis=1) <= 0):
        raise ValueError("No support force")
    distance = DISTANCE
    curve = cfg["curvature"]
    target_yaw = curve * distance
    goal = (
        np.array([math.sin(target_yaw), 1 - math.cos(target_yaw)]) / curve
        if curve
        else np.array([distance, 0])
    )
    cop = loads @ np.array([[x, y], [x, -y], [-x, y], [-x, -y]]) / loads.sum(axis=1)[:, None]
    omega = float(path.with_name("wheel_rad_s.txt").read_text())
    values = {
        "drive_rpm": omega * P["drive_ratio"] * 60 / math.tau,
        "speed_ref_m_s": cfg["speed_m_s"],
        "travel_m": length(xy),
        "yaw_deg": math.degrees(angles[-1] - angles[0]),
        "endpoint_error_m": np.linalg.norm(xy[-1] - xy[0] - goal),
        "yaw_error_deg": math.degrees(angles[-1] - angles[0] - target_yaw),
        "braking_m": length(xy[brake:]),
        "min_normal_n": loads.min(),
        "max_normal_n": loads.max(),
        "support_margin_mm": np.min([x, y] - abs(cop)),
        "peak_nm": a[:, 15].max(),
        "rack_shift_mm": 1000 * np.linalg.norm(a[:, 7:9] - xy, axis=1).max(),
        "min_height_mm": floor.min() * 1000,
        "end_speed_m_s": length(xy[-101:]) / (100 * dt),
        "final_rack_z_mm": data[-1, 9] * 1000,
    }
    return {k: round(float(v), 5) for k, v in values.items()}


def check(result):
    """Numerical regression bounds for the model only. Two turns are negative controls."""
    for name in SCENARIOS:
        m = result[name]
        if not (
            0 < m["drive_rpm"] <= P["rated_motor_rpm"]
            and m["min_normal_n"] > 0
            and m["support_margin_mm"] > 0
            and m["min_height_mm"] > 0
            and m["end_speed_m_s"] < 0.01
            and abs(m["final_rack_z_mm"]) < 1
            and 0 < m["braking_m"] < 0.5
            and abs(m["travel_m"] - DISTANCE) < 0.05
        ):
            raise ValueError(f"{name}: unexpected support, travel or stopping result")
        if (
            name in ("turn", "turn_offset")
            and m["peak_nm"] * P["sizing_factor"] > control(500)["max_nm"]
        ):
            raise ValueError(f"{name}: insufficient drive torque margin")
        if name in ("turn_open", "turn_rigid"):
            if abs(m["yaw_deg"]) > 1:
                raise ValueError(f"{name}: recheck the open-loop reference")
        elif abs(m["yaw_error_deg"]) > 1 or m["endpoint_error_m"] > 0.25:
            raise ValueError(f"{name}: trajectory deviation")


def main():
    result = {}
    for name, params in SCENARIOS.items():
        folder = OUT / name
        folder.mkdir(exist_ok=True, parents=True)
        sdf, cfg = inputs(*params)
        if name == "turn_open":
            cfg["yaw_feedback"] = False
        (folder / "world.sdf").write_text(sdf)
        (folder / "control.json").write_text(json.dumps(cfg))
        subprocess.run([OUT / "fixture", folder], check=True, timeout=120)
        result[name] = measure(folder / "trace.csv", cfg)
        print(name, result[name], flush=True)
    check(result)
    (OUT / "results.json").write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
