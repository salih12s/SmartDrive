"""Independent M-02 sizing and Gazebo inputs. SI units after reading M-01 dimensions."""

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

from ..m04.layout import DECK, GRIP
from ..m04.mass import composite, payload, vehicle_parts
from ..study import FAMILY, M01, M01_TARE, cycle

P = json.loads(Path(__file__).with_name("assumptions.json").read_text())
G = 9.80665
RADIUS = M01["wheel_diameter_mm"] / 2000
DISTANCE = M01["station_distance_mm"] / 1000
STROKE = M01["stroke_mm"] / 1000
EMPTY = P["body_kg"] + 4 * P["wheel_kg"] + P["moving_deck_kg"]
DECK_Z = M01["lowered_top_mm"] / 1000
RACK_Z = M01["rack_underside_mm"] / 1000
DT = 0.001


def sizing(gross, motor_w=P["drive_motor_w"]):
    cycle(gross)  # Includes the tare and single-trip mass checks.
    if not math.isfinite(motor_w) or motor_w <= 0:
        raise ValueError("Motor power must be positive and finite")
    total = EMPTY + gross
    speed = P["speed_m_s"]
    rpm = speed * 60 / (2 * math.pi * RADIUS)
    rated = P["rated_motor_rpm"] * 2 * math.pi / 60
    gear = P["gear_efficiency"]
    grade = math.radians(P["sizing_grade_deg"])
    rolling = total * G * P["rolling_coefficient"]
    # Solid-cylinder wheel inertia, no reflected rotor inertia.
    accel = (total + 4 * P["wheel_kg"] / 2) * P["accel_m_s2"]
    uphill = accel + rolling * math.cos(grade) + total * G * math.sin(grade)
    factor = P["sizing_factor"]
    lead = P["lead_mm"] / 1000
    lift_n = (gross + P["moving_deck_kg"]) * G
    lift_per_nm = 2 * math.pi * P["screw_efficiency"] * P["lift_ratio"] * gear / lead
    return {
        "total_kg": total,
        "rolling_n": rolling,
        "wheel_rpm": rpm,
        "drive_rpm": rpm * P["drive_ratio"],
        "flat_nm": (rolling + accel) * RADIUS / 4,
        "grade_design_nm": uphill * RADIUS / 4 * factor,
        "max_nm": motor_w / rated * P["drive_ratio"] * gear,
        "lift_rpm": P["lift_speed_m_s"] / lead * 60 * P["lift_ratio"],
        "lift_static_n": lift_n,
        "lift_design_n": lift_n * factor,
        "max_n": P["lift_motor_w"] / rated * lift_per_nm,
        "flat_design_nm": factor * (rolling + accel) * RADIUS / 4,
        "usable_wh": P["pack_v"] * P["pack_ah"] * P["usable_fraction"],
    }


def control(gross, direction=1, *, speed=None):
    spec = sizing(gross)
    if direction not in (-1, 1):
        raise ValueError("Expected forward or reverse")
    speed = P["speed_m_s"] if speed is None else speed
    if not 0 < speed <= P["speed_m_s"]:
        raise ValueError("Invalid speed")
    accel = P["accel_m_s2"]
    if speed**2 / accel > DISTANCE:
        raise ValueError("Route too short for the trapezoidal speed profile")
    if max(spec["drive_rpm"], spec["lift_rpm"]) > P["rated_motor_rpm"]:
        raise ValueError("Requested speed exceeds assumed motor speed")
    lift_duration = STROKE / P["lift_speed_m_s"]
    start = 1 + lift_duration
    brake = start + DISTANCE / speed
    down = brake + speed / accel + 1
    return {
        "dt": DT,
        "radius_m": RADIUS,
        "stroke_m": STROKE,
        "deck_weight_n": P["moving_deck_kg"] * G,
        "direction": direction,
        "speed_m_s": speed,
        "accel_m_s2": accel,
        "lift_speed_m_s": P["lift_speed_m_s"],
        "drive_start_s": start,
        "brake_start_s": brake,
        "down_start_s": down,
        "end_s": down + lift_duration + 0.75,
        "rolling_n": spec["rolling_n"],
        "max_nm": spec["max_nm"],
        "max_n": spec["max_n"],
    }


def tag(parent, name, value=None):
    child = ET.SubElement(parent, name)
    if value is not None:
        child.text = str(value)
    return child


def pose(parent, xyz, roll=0):
    tag(parent, "pose", " ".join(map(str, (*xyz, roll, 0, 0))))


def solid(link, label, xyz, size, color, wheel=False):
    for kind in ("collision", "visual"):
        shape = ET.SubElement(link, kind, name=label + "_" + kind)
        pose(shape, xyz, math.pi / 2 if wheel else 0)
        geom = tag(shape, "geometry")
        if wheel:
            cyl = tag(geom, "cylinder")
            tag(cyl, "radius", RADIUS)
            tag(cyl, "length", size[1])
        else:
            tag(tag(geom, "box"), "size", " ".join(map(str, size)))
        if kind == "collision":
            friction = tag(tag(tag(shape, "surface"), "friction"), "ode")
            for key in ("mu", "mu2"):
                tag(friction, key, P["friction"])
        else:
            tag(tag(shape, "material"), "diffuse", color + " 1")


def link(model, label, xyz, mass, size, wheel=False, parts=None):
    com = (0, 0, 0)
    if parts is not None:
        weight, com, tensor = composite(parts, xyz)
        if not math.isclose(weight, mass):
            raise ValueError("Component masses do not balance")
    obj = ET.SubElement(model, "link", name=label)
    pose(obj, xyz)
    inertial = tag(obj, "inertial")
    pose(inertial, com)
    tag(inertial, "mass", mass)
    inertia = tag(inertial, "inertia")
    if parts is not None:
        moments = tensor.diagonal()
        for key, i, j in (("ixy", 0, 1), ("ixz", 0, 2), ("iyz", 1, 2)):
            tag(inertia, key, float(tensor[i, j]))
    elif wheel:
        transverse = mass * (3 * RADIUS**2 + size[1] ** 2) / 12
        moments = (transverse, mass * RADIUS**2 / 2, transverse)
    else:
        moments = [mass * (sum(d * d for d in size) - d * d) / 12 for d in size]
    for key, value in zip(("ixx", "iyy", "izz"), moments):
        tag(inertia, key, value)
    return obj


def joint(model, label, child, kind, axis, effort):
    j = ET.SubElement(model, "joint", name=label, type=kind)
    tag(j, "parent", "body")
    tag(j, "child", child)
    a = tag(j, "axis")
    tag(a, "xyz", axis)
    limit = tag(a, "limit")
    tag(limit, "effort", effort)
    if kind == "prismatic":
        tag(limit, "lower", 0)
        tag(limit, "upper", STROKE)


def world(gross, offset=(0, 0), cargo_height=0.50):
    """Free rack, component inertia with simplified collision surfaces."""
    spec = sizing(gross)
    if gross > M01_TARE and (not math.isfinite(cargo_height) or cargo_height <= 0):
        raise ValueError("Loaded cases require a positive cargo height")
    if not all(math.isfinite(v) for v in offset):
        raise ValueError("Invalid goods offset")
    root = ET.Element("sdf", version="1.10")
    w = ET.SubElement(root, "world", name="ssdrive")
    tag(w, "gravity", f"0 0 {-G}")
    physics = ET.SubElement(w, "physics", name="step", type="ignored")
    tag(physics, "max_step_size", DT)
    tag(physics, "real_time_factor", 0)
    ET.SubElement(w, "plugin", filename="gz-sim-physics-system", name="gz::sim::systems::Physics")
    floor = ET.SubElement(w, "model", name="floor")
    tag(floor, "static", "true")
    ground = ET.SubElement(floor, "link", name="ground")
    solid(ground, "floor", (0, 0, -0.05), (2 * DISTANCE + 4, 6, 0.1), "0.3 0.3 0.3")
    bot = ET.SubElement(w, "model", name="m02")
    length, width, height = [v / 1000 for v in M01["chassis_mm"]]
    body_size = (length, width, height - 0.03)
    body = link(
        bot,
        "body",
        (0, 0, height - body_size[2] / 2),
        P["body_kg"],
        body_size,
        parts=vehicle_parts(False, P["body_kg"]),
    )
    solid(body, "shell", (0, 0, 0), body_size, "0.7 0.02 0.02")
    tire = (2 * RADIUS, M01["wheel_width_mm"] / 1000, 2 * RADIUS)
    for i, (a, b) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        pos = (a * M01["wheelbase_mm"] / 2000, b * M01["track_mm"] / 2000, RADIUS)
        wheel = link(bot, f"wheel{i}", pos, P["wheel_kg"], tire, wheel=True)
        solid(wheel, "tire", (0, 0, 0), tire, "0.05 0.05 0.05", wheel=True)
        joint(bot, f"drive{i}", f"wheel{i}", "revolute", "0 1 0", spec["max_nm"])
    deck_size = (*[d / 1000 for d in M01["platform_mm"]], (DECK + GRIP) / 1000)
    deck = link(
        bot,
        "deck",
        (0, 0, DECK_Z - deck_size[2] / 2),
        P["moving_deck_kg"],
        deck_size,
        parts=vehicle_parts(True, P["moving_deck_kg"]),
    )
    solid(deck, "deck", (0, 0, 0), deck_size, "1 0.7 0")
    joint(bot, "lift", "deck", "prismatic", "0 0 1", spec["max_n"])

    rack = ET.SubElement(w, "model", name="rack")
    l, b = [v / 1000 for v in FAMILY["M"]["carrier_mm"]]
    h, f = M01["rack_top_thickness_mm"] / 1000, M01["rack_foot_mm"] / 1000
    share = (gross - M01_TARE) / gross
    if not share:
        cargo_height = 0
    z = RACK_Z + h
    frame = link(
        rack,
        "frame",
        (0, 0, 0),
        gross,
        (l, b, z + cargo_height),
        parts=payload(gross, offset, cargo_height),
    )
    solid(frame, "support", (0, 0, RACK_Z + h / 2), (l, b, h), "0.6 0.7 0.8")
    for i in range(4):
        x = (l - f) / 2 * (-1 if i & 1 else 1)
        y = (b - f) / 2 * (-1 if i & 2 else 1)
        solid(frame, f"leg{i}", (x, y, RACK_Z / 2), (f, f, RACK_Z), "0.6 0.7 0.8")
    if share:
        solid(
            frame,
            "goods",
            (*offset, z + cargo_height / 2),
            (0.60, 0.48, cargo_height),
            "0.55 0.3 0.1",
        )
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")
