"""FreeCAD 1.1. Build a separate S-02 envelope without changing the RevF2 master."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cad import Z, box, cylinder, export, validate
from spec import (
    BASE,
    BOLTS,
    BORE,
    CARRIER,
    DEPTH,
    HERE,
    OUTER,
    POCKET_RADIUS,
    RELIEF_D,
    RELIEF_Z,
    RELIEFS,
    RIM_RADIUS,
    THROUGH,
    WELL,
    X,
)
from variants import small


def plate(z):
    h = OUTER[2]
    blank = box((X, 0, z + h / 2), OUTER, RIM_RADIUS)
    pocket = box((X, 0, z + BASE + (h - BASE + 2) / 2), (*WELL, h - BASE + 2), POCKET_RADIUS)
    solid = blank.cut(pocket)
    for x, y in BOLTS:
        solid = solid.cut(cylinder((X + x, y, z + h / 2), THROUGH / 2, h + 2, Z))
        solid = solid.cut(cylinder((X + x, y, z + h + (1 - DEPTH) / 2), BORE / 2, DEPTH + 1, Z))
    for x, y in RELIEFS:
        solid = solid.cut(
            cylinder((X + x, y, z + (RELIEF_Z - 1) / 2), RELIEF_D / 2, RELIEF_Z + 1, Z)
        )
    return solid


if __name__ == "__main__":
    base = [item for item in small() if item[0] != "Crate"]
    pads = [shape for name, _, shape in base if name.startswith("Tread")]
    z = max(shape.optimalBoundingBox(False).ZMax for shape in pads)
    frame = plate(z)
    cargo = box((X, 0, z + BASE + CARRIER[2] / 2), CARRIER)
    parts = [*base, ("S02 adapter", "metal", frame), ("CL6422 envelope", "gold", cargo)]
    validate(parts)
    distances = [pad.distToShape(frame)[0] for pad in pads]
    relief_gaps = [
        round(shape.distToShape(frame)[0], 4)
        for name, _, shape in base
        if name.startswith("DeckBolt") and shape.CenterOfMass.x < 0
    ]
    if len(pads) != 15 or max(distances) > 1e-6 or relief_gaps != [RELIEF_Z] * 2:
        raise ValueError((distances, relief_gaps))
    if frame.distToShape(cargo)[0] > 1e-6:
        raise ValueError("No contact with tray floor")
    export(parts, HERE / "SSDrive_S02.FCStd")
    export([("S02 adapter", "metal", frame)], HERE / "S02_Adapter.FCStd")
    data = {
        "solids": len(parts),
        "treads": len(pads),
        "plate_z_mm": round(z, 4),
        "deck_bolt_relief_mm": relief_gaps,
        "volume_mm3": round(frame.Volume, 5),
        "centre_mm": [round(v, 6) for v in frame.Solids[0].CenterOfMass],
    }
    print(data)
    (HERE / "geometry.json").write_text(json.dumps(data, indent=2) + "\n")

    # Independent conservative inner volume and six example packs, no mould details.
    import spec as dims

    floor = z + BASE + CARRIER[2] - 202
    shell = cargo.cut(box((X, 0, floor + 102), (*dims.INNER[:2], 204)))
    packs = [
        ("Sample pack", "red", box((X + x, y, floor + dims.PACK[2] / 2), dims.PACK))
        for x, y in dims.SLOTS
    ]
    alternative = [("Adapter", "metal", frame), ("BITO envelope", "gold", shell), *packs]
    validate(alternative)
    export(alternative, HERE / "S02_6pack.FCStd")
