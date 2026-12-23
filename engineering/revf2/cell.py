"""Simulation only. Check the shared station and integrate the paired RevF2 wheel positions."""

import json
from math import atan2, cos, hypot, isfinite, pi, sin
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELL = json.loads((HERE / "cell.json").read_text())
SPEC = json.loads(
    (HERE.parents[1] / "src/smartdrive_description/config/revf2.json").read_text()
)


def wrap(a):
    return atan2(sin(a), cos(a))


def transport(request):
    if (
        request["cell"] != CELL
        or request["station"] != "P01"
        or request["payload_kg"] != 0.08
        or request["part"] != "cube48"
    ):
        raise ValueError("Station, part or payload mismatch")
    if [
        SPEC[k] for k in ("wheelbase_mm", "track_mm", "radius_mm", "deck_mm", "grip_mm")
    ] != [
        1000 * CELL["wheelbase_m"],
        1000 * CELL["track_m"],
        1000 * CELL["wheel_radius_m"],
        [1000 * v for v in CELL["deck_m"]],
        [1000 * v for v in CELL["grip_m"][1:]],
    ]:
        raise ValueError("RevF2 description drift")
    track = request["samples"]
    if not 4 <= len(track) <= 3000:
        raise ValueError("Invalid sample count")
    radius = SPEC["radius_mm"] / 1000
    width = SPEC["track_mm"] / 1000
    x, y, yaw = 7.25, -0.5, 0.0
    measured = []
    distance = 0.0
    for i, row in enumerate(track):
        if len(row) != 5 or not all(isfinite(v) for v in row):
            raise ValueError("Invalid wheel sample")
        if i:
            left, right = [(row[j] - track[i - 1][j]) * radius for j in (3, 4)]
            ds, turn = (right + left) / 2, (right - left) / width
            if abs(ds) > 0.105001 or abs(turn) > 0.180001:
                raise ValueError("Step limit")
            distance += abs(ds)
            x += ds * cos(yaw + turn / 2)
            y += ds * sin(yaw + turn / 2)
            yaw = wrap(yaw + turn)
        if hypot(row[0] - x, row[1] - y) > 0.002 or abs(wrap(row[2] - yaw)) > 0.001:
            raise ValueError("Wheel odometry disagrees with dispatch")
        measured.append([x, y, yaw])
    if (
        hypot(x - 3.5, y + 4.35) > 0.002
        or abs(wrap(yaw - pi / 2)) > 0.001
        or any(track[-1][3:] != r[3:] for r in track[-3:])
    ):
        raise ValueError("No stationary handoff")
    return dict(
        docked=True,
        distance_m=round(distance, 6),
        pose=measured[-1],
        path=measured,
        vehicle=request["vehicle"],
        model=CELL["model"],
    )
