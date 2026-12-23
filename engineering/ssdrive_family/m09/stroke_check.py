"""Read-only FreeCAD scan. Run with the bundled FreeCAD Python interpreter."""

import json
from pathlib import Path

import assembly as rig
import drive as d


def measure():
    core = list(rig.base())
    checked = set()
    rig.validate(core, checked=checked)
    result = []
    for z in sorted([*range(0, 56, 5), 24.9, 25.1, 27.5]):
        body = core + list(rig.upper(z))
        station = list(rig.rack(max(0, d.DECK + z - d.ENTRY)))
        rig.validate(body + station, checked=checked.copy())
        pad = body[-1][2]
        gaps = [
            pad.distToShape(p)[0] for label, _, p in station if label == "Rack slat"
        ]
        contacts = sum(g < 1e-6 for g in gaps)
        if (
            abs(pad.BoundBox.ZMax - (d.DECK + z)) > 1e-5
            or abs(min(gaps) - max(0, d.ENTRY - d.DECK - z)) > 1e-5
            or contacts != (7 if z >= d.ENTRY - d.DECK else 0)
        ):
            raise ValueError((z, contacts, min(gaps)))
        result.append(
            {
                "stroke_mm": z,
                "parts": len(body + station),
                "gap_mm": round(min(gaps), 6),
                "contact_slats": contacts,
                "interferences": 0,
            }
        )
    return result


if __name__ == "__main__":
    data = measure()
    Path(__file__).with_name("stroke-results.json").write_text(
        json.dumps(data, indent=2) + "\n"
    )
    print(len(data), "positions", data[-1])
