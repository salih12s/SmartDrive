"""M-09 drive interface and load cases. Geometry in mm, forces in N."""

import json
import math
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
G = 9.80665
WHEELS = ((280, 190), (390, -190), (-390, 190), (-280, -190))
LENGTH, WIDTH = 1020, 450
RADIUS = 100
FACE = 148
GEAR_END = FACE - (154 - 59.5)
MOTOR_L = 166
MOTOR_END = GEAR_END - MOTOR_L
TAPS = [
    (54 * math.cos(math.radians(i * 45 + 22.5)), 54 * math.sin(math.radians(i * 45 + 22.5)))
    for i in range(8)
]
FIX = [(-46, 100), (46, 100)]
PLATE = (140, 190, 8)
HOLES = (
    [(0, 0, 94, "PILOT")]
    + [(x, z, 5, "M6_CORE") for x, z in TAPS]
    + [(x, z, 9, "M8_CLEAR") for x, z in FIX]
)
FAMILY = json.loads((HERE.parent / "family.json").read_text())
P = json.loads((HERE.parent / "m02/assumptions.json").read_text())
TARGET = FAMILY["M"]["target_kg"]
RACK = 40
DECK = 534
UP = DECK + 55
ENTRY = 559
# Mass budgets. Body includes motors, reducers, wheels and the fixed lift hardware.
FIXED, MOVING = 180, 40


def reaction(dx, dy, grade, ax, ay):
    masses = [
        (FIXED, 180),
        (MOVING, UP - 35),
        (12, UP - ENTRY / 2),
        (RACK - 12, UP + 15),
        (TARGET - RACK, UP + 30 + 450),
    ]
    mass = sum(m for m, _ in masses)
    h = sum(m * z for m, z in masses) / mass
    theta = math.radians(grade)
    gn = G * math.cos(theta)
    cx = (TARGET - RACK) * dx / mass - h * (ax + G * math.sin(theta)) / gn
    cy = (TARGET - RACK) * dy / mass - h * ay / gn
    # Parallelogram x=335*i-55*j, y=190*j. Transform load into support coordinates.
    a = (WHEELS[0][0] - WHEELS[2][0]) / 2
    b = WHEELS[0][1]
    skew = (WHEELS[1][0] - WHEELS[0][0]) / 2
    v = cy / b
    u = (cx + skew * v) / a
    n = mass * gn
    forces = [n / 4 * (1 + math.copysign(1, x) * u + math.copysign(1, y) * v) for x, y in WHEELS]
    for expected, actual in zip(
        (n, n * cx, n * cy),
        (sum(forces), *(sum(w[i] * f for w, f in zip(WHEELS, forces)) for i in range(2))),
    ):
        if not math.isclose(expected, actual, abs_tol=1e-8):
            raise ValueError("Support moment balance")
    return {"case": [dx, dy, grade, ax, ay], "cg_z_mm": h, "centre_mm": [cx, cy], "wheel_n": forces}


def clearance(yaw, offset=15):
    t = math.radians(abs(yaw))
    return (520 - WIDTH * math.cos(t) - LENGTH * math.sin(t)) / 2 - abs(offset)


def calculate():
    rev = json.loads((HERE.parent / "m04/review.json").read_text())
    rows = [
        reaction(*case)
        for case in product((-80, 80), (-40, 40), (-5, 0, 5), (-0.35, 0, 0.35), (-0.1, 0, 0.1))
    ]
    lo = min(rows, key=lambda row: min(row["wheel_n"]))
    hi = max(rows, key=lambda row: max(row["wheel_n"]))
    centred = max(
        max(reaction(dx, dy, g, a, b)["wheel_n"])
        for dx, dy, g, a, b in product(
            (-40, 40), (-20, 20), (-5, 0, 5), (-0.35, 0, 0.35), (-0.1, 0, 0.1)
        )
    )
    maximum = max(hi["wheel_n"])
    minimum = min(lo["wheel_n"])
    mass = FIXED + MOVING + TARGET
    radius = RADIUS / 1000
    ratio = 40
    angle = math.radians(P["sizing_grade_deg"])
    # 1 kg.cm² = 1e-4 kg.m². Reflect motor and gearbox inertia at wheel.
    inertia = (258.9 + (0.4 + 0.81) * ratio**2) * 1e-4
    force = (
        mass * G * (math.sin(angle) + P["rolling_coefficient"] * math.cos(angle))
        + (mass + 4 * inertia / radius**2) * P["accel_m_s2"]
    )
    design = force * radius * P["sizing_factor"] / 4
    torque = min(60, 1.6 * ratio * P["gear_efficiency"])
    plate = (
        (PLATE[0] * PLATE[1] - sum(math.pi * d**2 / 4 for _, _, d, _ in HOLES)) * PLATE[2] * 7850e-9
    )
    return {
        "rev_b_max_n": rev["sweep"]["max_n"],
        "rev_b_turn_160_nm": rev["drive"]["turn_with_factor_nm"] * 80 / 70,
        "cases": len(rows),
        "reduced_offset_max_n": centred,
        "kg": mass,
        "plate_kg": plate,
        "drive_four_kg": 4 * (plate + 5.5 + 4.3 + 1.9),
        "min_case": lo,
        "max_case": hi,
        "max_n": maximum,
        "min_n": minimum,
        "radial_ratio": 4100 / maximum,
        "radial_1p5_n": maximum * 1.5,
        "grade_design_nm": design,
        "drive_rpm": P["speed_m_s"] * 60 * ratio / (2 * math.pi * radius),
        "hold_nm": mass * G * math.sin(angle) * radius / 4,
        "torque_nm": torque,
        "equal_drive_mu": force / (4 * minimum) if minimum > 0 else None,
        "aligned_width_deficit_mm": -2 * MOTOR_END,
        "shoulder_to_tire_mm": 160 - (FACE + PLATE[2]),
        "entry_mm": ENTRY - DECK,
        "lift_mm": UP - ENTRY,
        "side_2_deg_mm": clearance(2),
        "side_1_deg_mm": clearance(1),
        "turn_diameter_mm": math.hypot(LENGTH, WIDTH) + 60,
    }


def dxf():
    lines = ["0", "SECTION", "2", "ENTITIES"]
    corners = [(-70, -70), (70, -70), (70, 120), (-70, 120)]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        lines.extend([0, "LINE", 8, "OUTLINE", 10, a[0], 20, a[1], 11, b[0], 21, b[1]])
    for x, z, d, layer in HOLES:
        lines.extend([0, "CIRCLE", 8, layer, 10, x, 20, z, 40, d / 2])
    return "\n".join(map(str, lines + [0, "ENDSEC", 0, "EOF"])) + "\n"


if __name__ == "__main__":
    (HERE / "results.json").write_text(json.dumps(calculate(), indent=2) + "\n")
    (HERE / "M09-02.dxf").write_text(dxf())
