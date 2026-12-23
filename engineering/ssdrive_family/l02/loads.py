"""SSDrive L static load screening with bearing load sensitivity."""

import json
from math import cos, isclose, pi, radians, sin, tan
from pathlib import Path

if __package__:
    from . import transmission as tr
else:
    import transmission as tr

ROOT = Path(__file__).resolve().parent


def solve():
    g = 9.81
    payload = json.loads((ROOT.parent / "family.json").read_text())["L"]["target_kg"]
    mass = payload + 500
    grade = radians(3)
    factor = 1.5
    a = radians(0.5)
    N = mass * g * cos(grade)
    ex = payload / mass * 100 + 800 * (tan(grade) + 0.25 / g / cos(grade))
    ey = payload / mass * 60 + 800 * 0.1 / g / cos(grade)
    reactions = [
        (x, y, N * (1 / 6 + x * ex / (4 * 435**2) + y * ey / (6 * 277**2)))
        for x in (-435, 0, 435)
        for y in (-277, 277)
    ]
    assert isclose(sum(r for x, y, r in reactions), N)
    assert isclose(sum(x * r for x, y, r in reactions), N * ex)
    assert isclose(sum(y * r for x, y, r in reactions), N * ey)
    assert min(r for x, y, r in reactions) > 0
    P = factor * max(r for x, y, r in reactions)
    F = mass * (0.25 + g * (sin(grade) + 0.02 * cos(grade)))
    jacks = [
        (x, y, g / 4 * (140 + payload * (1 + 100 / x + 60 / y)))
        for x in (-305, 305)
        for y in (-105, 105)
    ]
    assert isclose(sum(r for x, y, r in jacks), g * (140 + payload))
    Q = factor * max(r for x, y, r in jacks)
    I = (70 * 90**3 - 58 * 78**3) / 12
    return {
        "gross_kg": mass,
        "belt_layout": [
            {
                "wheel_x_mm": x,
                "side": k,
                "motor_x_mm": u,
                "motor_z_mm": z,
                "centre_mm": c,
                "pitch_mm": p,
                "wrap_deg": w,
            }
            for x in (-435, 0, 435)
            for k in (-1, 1)
            for u, z, c, p, w in [tr.station(x, k)]
        ],
        "bearing_sensitivity": tr.bearing_cases(P, factor * F / 6),
        "belt_delta_N": 12610 / tr.r,
        "runner_inner_gap_nom_mm": 300 - 145 / 2,
        "runner_inner_gap_min_centered_mm": 398.5 - 103 - 150 / 2,
        "longitudinal_pad_reserve_mm": 598.5 - 520 * cos(a) - 345 * sin(a),
        "mid_board_coverage_margin_mm": 345 * cos(a) - 520 * sin(a) - 5 - 150 / 2,
        "table_steel_kg": 1.06 * 0.7 * 0.02 * 7850,
        "old_grip_overlap_mm": 325 - 300,
        "old_example_mm": 325 * cos(radians(2)) - 520 * sin(radians(2)) - 15 - 300,
        "pad_min_mm": 345 * cos(a) - 520 * sin(a) - 5 - (401.5 - 97),
        "dock_min_mm": 398.5 * cos(a) - 601.5 * sin(a) - 5 - 370,
        "side_clear_mm": 370 - 350 * cos(a) - 530 * sin(a) - 5,
        "frame_clear_mm": 370 - 320 * cos(a) - 640 * sin(a) - 5,
        "wheel_x_y_N": reactions,
        "peak_design_wheel_kg": P / g,
        "outer_bearing_N": P * 102 / 50,
        "inner_bearing_N": -P * 52 / 50,
        "shaft_nominal_bending_MPa": 32 * P * 52 / (pi * 30**3),
        "traction_N": F,
        "design_torque_each_Nm": factor * F * 0.1 / 6,
        "torque_belt_Nm": 12.61 * 4 * 0.90,
        "speed_m_s": pi * 0.2 * 60 / 4 / 60,
        "jack_x_y_N": jacks,
        "jack_design_N": Q,
        "rail_I_mm4": I,
        "rail_MPa": Q * 435 / 4 * 45 / I,
        "rail_deflection_mm": Q * 435**3 / (48 * 210000 * I),
        "tube_ground_mm": 255 - (121 + 70 + 5),
        "table_closed_mm": 255 + 74 + 16 + 22 + 29 + 20 + 4,
    }
