"""Prepare uncased S and L views from the same solids as their CAD assemblies."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "s02"))
from assembly import plate
from cad import preview
from l02.cad_l02 import assembly
from variants import small

base = [item for item in small() if item[0] != "Crate"]
z = max(shape.optimalBoundingBox(False).ZMax for name, _, shape in base if name.startswith("Tread"))
if "--large" not in sys.argv:
    preview("S02", [*base, ("Adapter", "gold", plate(z))])
colors = {
    "GearmotorEnvelope": "red",
    "BeltEnvelope": "rubber",
    "Pinion": "gold",
    "Pulley": "gold",
    "Wheel": "rubber",
    "Rail": "oxide",
    "Jack": "red",
    "Socket": "gold",
    "Seat": "red",
    "Tube": "oxide",
    "Bridge": "metal",
    "Input": "gold",
}
hidden = {"Dock", "Leg", "Runner", "Block", "Stringer", "Board", "Pad", "Table"}
preview("L02", [(key, colors.get(key, "metal"), s) for key, s in assembly(70) if key not in hidden])
