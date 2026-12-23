"""Publish the M04 FreeCAD triangulation for the offline local viewer."""

import json
from pathlib import Path

from ..m08.drawings import PARTS
from ..study import ROOT
from .layout import KG, MOVING, layout


def publish():
    meshes = json.loads((ROOT / "build/ssdrive_family/internal.json").read_text())
    parts = []
    for mesh, part in zip(meshes, layout(0, 0), strict=True):
        code, color, points, triangles = mesh
        name, _, xyz, size, _ = part
        if code != name:
            raise ValueError("Regenerate M-04 CAD first")
        parts.append(
            {
                "key": code,
                "name": PARTS[code],
                "xyz": xyz,
                "kg": KG[code],
                "size": ("Ø" if len(size) == 2 else "") + " × ".join(f"{v:g}" for v in size),
                "moving": code in MOVING,
                "color": color,
                "v": [round(v, 4) for p in points for v in p],
                "f": [v for tri in triangles for v in tri],
            }
        )
    Path(__file__).with_name("geometry.js").write_text(
        "window.ssdriveParts=" + json.dumps(parts, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    publish()
