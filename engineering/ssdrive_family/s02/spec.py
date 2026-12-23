"""S-02 nominal design inputs, all geometry in millimetres."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ROBOT = json.loads((ROOT / "src/smartdrive_description/config/revf2.json").read_text())
FAMILY = json.loads((HERE.parent / "family.json").read_text())["S"]

X = -165.0
OUTER = (448, 648, 20)
WELL = (408, 608)
RIM_RADIUS = 28
POCKET_RADIUS = 4
BASE = 6
THROUGH = 6.6
BORE = 13
DEPTH = 7.5
BOLTS = [(i * 214, j * 140) for i in (-1, 1) for j in (-1, 1)]
RELIEFS = [(-336 - X, j * 300) for j in (-1, 1)]
RELIEF_D = 18
RELIEF_Z = 2.5
DENSITY = 2700.0
CARRIER = (400, 600, 220)
TARE = 2.190
LIMIT = 50.0
G = 9.80665

# BITO 43-19031. Inner box uses the narrower base, with no assumption on the upper flare.
INNER = (359, 559, 186)
PACK = (160, 165, 160)
SLOTS = [(x, y) for x in (-86, 86) for y in (-180, 0, 180)]
UNIT_KG = 15
