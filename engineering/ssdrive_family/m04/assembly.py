"""Generate M-04 Rev B, check independent wheel travel, contact and sliding fits."""

import json
import sys
from functools import cache
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cad import Y, Z, box, cylinder, export, preview, rack, validate

from engineering.ssdrive_family.m04.layout import (
    BOLT_X,
    GUIDES,
    HOLES,
    M01,
    PLATE,
    layout,
)

HERE = Path(__file__).parent


@cache
def part(name, color, pos, size, kind):
    _x, y, z = pos
    if len(size) == 3:
        shape = box(pos, size, 58 if kind == "rim" else 0)
        if kind == "rail":
            shape = shape.cut(box(pos, (size[0] + 2, size[1] - 6, size[2] - 6)))
            for u in BOLT_X:
                shape = shape.cut(cylinder((u, y, z), 4.5, 60))
        elif kind == "plate":
            for u, v, d in HOLES:
                shape = shape.cut(cylinder((u, v, z), d / 2, size[2] + 2))
        elif kind == "rim":
            shape = shape.cut(box(pos, (*PLATE[:2], 18)))
        elif kind == "cover":
            for u, v, d in [(0, 0, 76)] + [(a, b, 30) for a, b in GUIDES]:
                shape = shape.cut(cylinder((u, v, z), d / 2, 6))
    else:
        axis = Y if kind in ("y", "bearing") else Z
        shape = cylinder(pos, size[0] / 2, size[1], axis)
        if kind in ("bush", "flange", "case", "bearing"):
            bore = {"bush": 20.2, "flange": 28, "case": 35, "bearing": 22}[kind]
            shape = shape.cut(cylinder(pos, bore / 2, size[1] + 2, axis))
    return name, color, shape


@cache
def carrier_parts(lift):
    return tuple(rack(lift))


def separation(s, t, distances):
    key = (id(s), id(t))
    if key not in distances:
        distances[key] = s.distToShape(t)[0]
    return distances[key]


def verify():
    # Rigid groups move independently along Z. Cover the end combinations and
    # transitions at first contact. Geometry is checked in the chassis frame.
    cases = [(stroke, (d,) * 4) for stroke in (0, 25, 55) for d in (-4, 0, 4)]
    cases.extend(
        (stroke, d) for stroke in (0, 55) for d in product((-4, 4), repeat=4) if len(set(d)) > 1
    )
    record = []
    # Cached solids are immutable. Only identical solids at identical coordinates
    # share intersection/distance results across independent wheel combinations.
    checked = set()
    distances = {}

    for stroke, deltas in cases:
        assembly = [part(*row) for row in layout(stroke, deltas)]
        lift = max(0, stroke + M01["lowered_top_mm"] - M01["rack_underside_mm"])
        carrier = list(carrier_parts(lift))
        validate(assembly + carrier, floor_z=min(0, min(deltas)), checked=checked)
        groups = {}
        for name, _, solid in assembly + carrier:
            groups.setdefault(name, []).append(solid)

        def gap(a, b, groups=groups):
            return min(separation(s, t, distances) for s in groups[a] for t in groups[b])

        for a, b in [
            ("Deck", "Ram"),
            ("Rod", "Deck"),
            ("Rim", "Bridge"),
            ("Driver", "Beam"),
            ("MCU", "Beam"),
            ("IPC", "Beam"),
            ("Scan", "Mount"),
            ("LiftCtrl", "SideShelf"),
            ("Fuse", "SideShelf"),
            ("SideShelf", "Angle"),
            ("Angle", "Rail"),
            ("Gear", "Truck"),
            ("Motor", "Truck"),
            ("Pad", "Truck"),
            ("Cheek", "Sill"),
            ("Mount", "Beam"),
            ("Pad", "Bridge"),
            ("LiftGear", "Sill"),
            ("Cell", "Tray"),
            ("Clamp", "Rail"),
            ("Cheek", "Rail"),
            ("Bearing", "Shaft"),
            ("Support", "Cover"),
            ("Flange", "Bridge"),
            ("Shaft", "Wheel"),
        ]:
            if any(min(separation(s, t, distances) for t in groups[b]) > 1e-5 for s in groups[a]):
                raise ValueError(("Detached component", a, b))
        contacts = sum(separation(s, groups["Grip"][0], distances) < 1e-5 for s in groups["Slat"])
        if contacts != (7 if stroke >= 25 else 0):
            raise ValueError(("Unexpected rack support", contacts))
        record.append(
            {
                "stroke_mm": stroke,
                "wheels_mm": deltas,
                "slats": contacts,
                "grip_gap_mm": round(gap("Grip", "Slat"), 4),
                "bearing_rail_mm": round(gap("Bearing", "Rail"), 4),
                "tyre_rail_mm": round(gap("Wheel", "Rail"), 4),
                "rod_cell_mm": round(gap("Rod", "Cell"), 4),
                "cover_deck_mm": round(gap("Cover", "Deck"), 4),
            }
        )
        print(stroke, deltas, len(assembly), flush=True)
        if stroke == 55 and deltas == (0,) * 4:
            export(assembly, HERE / "SSDrive_M04.FCStd")
            preview("internal", assembly)
    (HERE / "checks.json").write_text(
        json.dumps({"solids": len(assembly), "rack": len(carrier), "cases": record}, indent=2)
        + "\n"
    )


if __name__ == "__main__":
    verify()
