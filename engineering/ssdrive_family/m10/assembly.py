"""M-10 concept assembly, dimensions in mm. FreeCAD 1.1 Python."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "m09"))
from assembly import base, rack, upper
from cad import V, Y, Z, box, cylinder, export, validate


def fixed():
    keep = {
        "Tray",
        "Cell",
        "Hanger",
        "Terminals",
        "Bracket",
        "Controls reserve",
        "Control tray",
    }
    yield from (item for item in base() if item[0] in keep)
    for s in (-1, 1):
        mid = (0, s * 95, 200)
        yield "Spine", "oxide", box(mid, (940, 40, 40)).cut(box(mid, (942, 34, 34)))
        ledge = (0, s * 131.5, 200)
        yield "Rail", "metal", box(ledge, (420, 33, 40)).cut(box(ledge, (422, 27, 34)))
        yield "Side cover", "red", box((0, s * 222, 128), (470, 6, 182))
        yield "Cover bridge", "red", box((0, s * 183.5, 212), (408, 71, 8))
        yield "Cross", "oxide", box((s * 202, 0, 200), (32, 150, 40))
        x = 400 * s
        yield (
            "Kingpin support",
            "metal",
            box((x, 0, 200), (126, 150, 40)).cut(cylinder((x, 0, 200), 23, 42)),
        )
        yield (
            "Thrust ring",
            "gold",
            cylinder((x, 0, 170), 57, 20).cut(cylinder((x, 0, 170), 23, 22)),
        )
        yield "Pivot", "metal", cylinder((x, 0, 190), 22, 60)
        yield "Steering drive reserve", "red", box((x, 0, 267), (115, 118, 94), 12)
        yield "Bumper stay", "oxide", box((s * 503, 0, 210), (80, 75, 20))
        yield "End cover", "red", box((s * 546, 0, 206), (6, 220, 45))


def axles(angle):
    for end in (-1, 1):
        x = 400 * end
        items = [("Bridge", "metal", box((x, 0, 100), (120, 104, 120)))]
        for side in (-1, 1):

            def hub(y, r, w, x=x, side=side):
                return cylinder((x, side * y, 100), r, w, Y)

            items.extend(
                [
                    ("Hub motor reserve", "oxide", hub(104, 59, 104)),
                    ("Stub", "gold", hub(158, 32, 4)),
                    ("Rim", "gold", hub(190, 77.5, 60)),
                    ("Tyre", "rubber", hub(190, 100, 60).cut(hub(190, 77.5, 62))),
                ]
            )
        for label, colour, part in items:
            part.rotate(V(x, 0, 0), Z, end * angle)
            yield label, colour, part


def main():
    frame = list(fixed())
    poses = []
    checked = set()
    validate(frame, checked=checked)
    for angle in [0, 5, -5, 9.09, -9.09, 10.89, -10.89]:
        rolling = list(axles(angle))
        body = frame + rolling
        validate(body, checked=checked.copy())
        local = set()
        validate(body, checked=local)
        for z in (0, 25, 55):
            lift = list(upper(z))
            stand = list(rack(max(0, z - 25)))
            all_parts = body + lift + stand
            validate(all_parts, checked=local.copy())
            if angle == 0 and z == 0 or angle == 9.09 and z == 55:
                export(
                    all_parts,
                    HERE
                    / ("SSDrive_M10.FCStd" if z == 0 else "SSDrive_M10_turn.FCStd"),
                )
            gap = min(
                p.distToShape(q)[0]
                for n, _, p in rolling
                if n == "Tyre"
                for m, _, q in stand
                if m == "Rack leg"
            )
            if gap <= 0 or abs(lift[-1][-1].BoundBox.ZMax - 534 - z) > 1e-6:
                raise ValueError("Unexpected clearance")
            poses.append(
                {
                    "angle_deg": angle,
                    "stroke_mm": z,
                    "solids": len(all_parts),
                    "min_tire_leg_mm": round(gap, 4),
                    "interferences": 0,
                }
            )
    (HERE / "assembly.json").write_text(json.dumps(poses, indent=2) + "\n")
    print(len(poses), min(v["min_tire_leg_mm"] for v in poses))


if __name__ == "__main__":
    main()
