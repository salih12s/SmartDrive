"""Rev B calculation sheet, SI except beam/clearance geometry (N, mm, MPa)."""

import csv
import json
import math
from itertools import product
from pathlib import Path

import numpy as np

from ..m02.model import DECK_Z, RACK_Z, RADIUS, STROKE, G, P, sizing
from ..placement import CRATE_X, DOCK_OPEN, PALLET_GRIP, PLATFORM
from ..study import FAMILY, HERE, M01, M01_TARE
from .layout import CELL, DECK, KG, PITCH, RAIL, SILL, layout
from .mass import composite, payload, vehicle_parts

OUT = Path(__file__).parent
A = M01["wheelbase_mm"] / 2000
B = M01["track_mm"] / 2000
WHEELS = [(sx * A, sy * B) for sx, sy in product((1, -1), repeat=2)]
TARGET = FAMILY["M"]["target_kg"]


def loaded(gross, offset, height, stroke=STROKE):
    fixed = vehicle_parts(False, P["body_kg"])
    moving = vehicle_parts(True, P["moving_deck_kg"], stroke * 1000)
    wheels = [
        (P["wheel_kg"], (x, y, RADIUS), (2 * RADIUS, M01["wheel_width_mm"] / 1000, 2 * RADIUS))
        for x, y in WHEELS
    ]
    h = DECK_Z + stroke - RACK_Z
    if h < 0:
        raise ValueError("Carrier is not lifted")
    rack = [(m, (x, y, z + h), s) for m, (x, y, z), s in payload(gross, offset, height)]
    return composite(fixed + moving + wheels + rack)[:2]


def reactions(gross, offset, height, grade=0, ax=0, ay=0):
    """Quasi-static normal reactions for four equally stiff vertical supports."""
    if not all(math.isfinite(v) for v in (grade, ax, ay)) or abs(grade) >= 90:
        raise ValueError("Invalid inclination or acceleration")
    m, (x, y, z) = loaded(gross, offset, height)
    theta = math.radians(grade)
    gn = G * math.cos(theta)
    cx = x - z * (ax + G * math.sin(theta)) / gn
    cy = y - z * ay / gn
    n = m * gn
    forces = [n / 4 * (1 + u * cx / A**2 + v * cy / B**2) for u, v in WHEELS]
    moments = np.array([[1, u, v] for u, v in WHEELS]).T @ forces
    if not np.allclose(moments, [n, n * cx, n * cy], atol=1e-8):
        raise ArithmeticError("Unbalanced support reactions")
    return {
        "kg": m,
        "cg_mm": [1000 * x, 1000 * y, 1000 * z],
        "centre_mm": [cx * 1000, cy * 1000],
        "wheel_n": forces,
        "four_contacts": min(forces) > 0,
        "margin_mm": 1000 * min(A - abs(cx), B - abs(cy)),
    }


def beam(load, span, width, height, modulus, wall=0):
    """Central concentrated load on a simply supported prismatic beam."""
    if min(load, span, width, height, modulus) <= 0 or wall < 0 or 2 * wall >= min(width, height):
        raise ValueError("Invalid beam dimensions or load")
    inertia = width * height**3 / 12
    if wall:
        inertia -= (width - 2 * wall) * (height - 2 * wall) ** 3 / 12
    return {
        "load_n": load,
        "span_mm": span,
        "i_mm4": inertia,
        "stress_mpa": load * span * height / (8 * inertia),
        "deflection_mm": load * span**3 / (48 * modulus * inertia),
    }


def dimensions():
    low, high = [{name: (pos, size) for name, _, pos, size, _ in layout(z, 0)} for z in (0, 55)]

    def ends(p):
        (_, _, z), dims = p
        return z - dims[-1] / 2, z + dims[-1] / 2

    def overlap(k, j):
        return min(
            min(ends(d[k])[1], ends(d[j])[1]) - max(ends(d[k])[0], ends(d[j])[0])
            for d in (low, high)
        )

    return {
        "bush_engagement_mm": overlap("Rod", "Bushing"),
        "ram_engagement_mm": overlap("Ram", "ScrewCase"),
        "ram_bottom_mm": ends(low["Ram"])[0] - ends(low["ScrewCase"])[0],
        "cell_gap_mm": PITCH - CELL[1],
        "cell_terminal_mm": ends(low["Terminals"])[0] - ends(low["Cell"])[1],
        "cell_to_clamp_mm": low["Clamp"][0][1] - low["Clamp"][1][1] / 2 - (7 * PITCH + CELL[1]) / 2,
        "deck_to_cover_mm": ends(low["Deck"])[0] - ends(low["Cover"])[1],
        "branch_to_cover_mm": ends(low["Cover"])[0] - ends(low["Branch"])[1],
    }


def sweep():
    for dx, dy, grade, ax, ay in product(
        (-0.08, 0.08), (-0.04, 0.04), (-5, 0, 5), (-0.35, 0, 0.35), (-0.1, 0, 0.1)
    ):
        r = reactions(TARGET, (dx, dy), 0.9, grade, ax, ay)
        yield [dx, dy, grade, ax, ay, *r["centre_mm"], *r["wheel_n"], r["margin_mm"]]


def sheet():
    spec = sizing(TARGET)
    design = spec["lift_design_n"]
    rows = list(sweep())
    nmin = min(min(row[7:11]) for row in rows)
    nmax = max(max(row[7:11]) for row in rows)
    # Assumed E values are screening inputs, not certified grades.
    rails = beam(design / 2, 2 * A * 1000, *RAIL[1:], 210000, 3)
    sill = beam(design, 256, SILL[0], SILL[2], 210000)
    # Each half of the deck is treated as a cantilever with a uniform strip load.
    arm = M01["platform_mm"][0] / 2
    width = M01["platform_mm"][1]
    inertia = width * DECK**3 / 12
    half = design / 2
    deck = {
        "deflection_mm": half * arm**3 / (8 * 70000 * inertia),
        "stress_mpa": half * arm * DECK / (4 * inertia),
    }
    # A 16 mm hypothetical screw root, 180 mm unsupported, fixed-free K=2.
    euler = math.pi**2 * 210000 * (math.pi * 16**4 / 64) / (2 * 180) ** 2
    force = spec["grade_design_nm"] / P["sizing_factor"] / RADIUS
    drive = P["drive_ratio"] * P["gear_efficiency"]
    theta = math.radians(P["sizing_grade_deg"])
    holding = spec["total_kg"] * G * math.sin(theta) * RADIUS / 4
    bus_w = 4 * P["drive_motor_w"] / P["motor_and_driver_efficiency"] + P["auxiliary_w"]
    fixed = vehicle_parts(False, P["body_kg"])
    moving = vehicle_parts(True, P["moving_deck_kg"])
    moment = (TARGET - M01_TARE) * G * math.hypot(0.08, 0.04)
    turns = json.loads((HERE / "m03/results.json").read_text())
    peaks = {
        name: max(turns[k]["peak_nm"] for k in (name, name + "_offset"))
        for name in ("turn", "turn_mid", "turn_fast")
    }
    peak = peaks["turn"]
    corners = dimensions()
    # Stroke loss from M-02 static compliance. The beam values are a sensitivity case.
    initial = 1000 * (DECK_Z + STROKE - RACK_Z)
    residual = (
        initial - TARGET * G / 2000 - 4 - sum(v["deflection_mm"] for v in (rails, sill, deck))
    )
    # Worst analytical corner load and the design torque are deliberately combined.
    # Cantilever arm is measured from the bearing centre to the wheel midplane.
    places = {key: (pos, size) for key, _, pos, size, _ in layout(0, 0)}
    shaft_d = places["Shaft"][1][0]
    arm_mm = abs(places["Wheel"][0][1] - places["Bearing"][0][1])
    bending = 32 * nmax * arm_mm / (math.pi * shaft_d**3)
    torsion = (
        16 * max(spec["grade_design_nm"], peak * P["sizing_factor"]) * 1000 / (math.pi * shaft_d**3)
    )
    # Plan-view line from the assumed optical centre to the nearest box corner.
    # A centre at x=421 sees the side enclosure starting at y=41, extending to x=438.
    sensor = places["Scan"][0]
    module, dims = places["IO"]
    view = math.degrees(
        math.atan2(abs(module[1]) - dims[1] / 2, module[0] + dims[0] / 2 - sensor[0])
    )
    # Independent footprint sensitivity. Yaw projection is conservative for rounded edges.
    angle = math.radians(2)
    shifted_l = (DOCK_OPEN - PLATFORM[1] * math.cos(angle) - PLATFORM[0] * math.sin(angle)) / 2 - 15
    shifted_s = math.degrees(math.atan2(310, CRATE_X + 200 + 10 - 365)) - 135
    return {
        "shaft": {
            "diameter_mm": shaft_d,
            "arm_mm": arm_mm,
            "bending_mpa": bending,
            "torsion_mpa": torsion,
            "von_mises_mpa": math.hypot(bending, math.sqrt(3) * torsion),
        },
        "sensor": {"box_limited_half_angle_deg": view, "side_gap_deg": 180 - 2 * view},
        "variants": {
            "S_scan_margin_10mm_deg": shifted_s,
            "L_side_2deg_15mm_mm": shifted_l,
            "L_outer_contact_15mm_mm": PALLET_GRIP[1] / 2 - 280 - 15,
        },
        "mass": {
            "item_kg": sum(KG[k] for k, *_ in layout(0, 0)),
            "body_reserve_kg": fixed[-1][0],
            "deck_reserve_kg": moving[-1][0],
        },
        "normal": reactions(TARGET, (0, 0), 0.50),
        "shifted": reactions(TARGET, (0.08, 0.04), 0.90),
        "sweep": {
            "cases": len(rows),
            "min_n": nmin,
            "max_n": nmax,
            "min_margin_mm": min(row[-1] for row in rows),
            "min_spring_n_mm_from_unloaded": nmax / 4,
            "equal_drive_friction_required": math.hypot(force, spec["total_kg"] * 0.1 / 4) / nmin,
        },
        "clearances": corners,
        "rails": rails,
        "sill": sill,
        "deck": deck,
        "floor_sensitivity_mm": residual,
        "actuator": {
            "screw_euler_n": euler,
            "screw_stress_mpa": design / (math.pi * 16**2 / 4),
            "screw_design_nm": design * P["lead_mm"] / 1000 / (math.tau * P["screw_efficiency"]),
            "offset_moment_nm": moment,
            "equivalent_guide_couple_n": moment * 1000 / corners["bush_engagement_mm"],
        },
        "drive": {
            "comparison_nm": peaks,
            "hold_per_wheel_nm": holding,
            "turn_peak_nm": peak,
            "turn_with_factor_nm": peak * P["sizing_factor"],
            "assumed_limit_nm": spec["max_nm"],
            "turn_with_factor_within_limit": peak * P["sizing_factor"] <= spec["max_nm"],
            "equivalent_rated_w": max(spec["grade_design_nm"], peak * P["sizing_factor"])
            / drive
            * math.tau
            * P["rated_motor_rpm"]
            / 60,
        },
        "battery": {
            "nominal_wh": P["pack_v"] * P["pack_ah"],
            "usable_wh": spec["usable_wh"],
            "drive_bus_w": bus_w,
            "drive_bus_a_at_nominal": bus_w / P["pack_v"],
        },
    }


def main():
    with (OUT / "loads.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "dx_m",
                "dy_m",
                "grade_deg",
                "ax_m_s2",
                "ay_m_s2",
                "cop_x_mm",
                "cop_y_mm",
                "FL_n",
                "FR_n",
                "RL_n",
                "RR_n",
                "edge_mm",
            ]
        )
        writer.writerows([round(v, 5) for v in row] for row in sweep())
    (OUT / "review.json").write_text(json.dumps(sheet(), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
