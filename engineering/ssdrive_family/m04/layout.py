"""Rev B. Nominal envelopes in mm above the floor at zero wheel travel."""

from ..study import M01

L, W = M01["platform_mm"]
GUIDES = [(i * 221, j * 110) for i in (-1, 1) for j in (-1, 1)]
PLATE = (780, 320, 8)
CELL = (149.1, 27.1, 94.8)  # LF32 dimensional maxima at the drawing's specified compression
PITCH = 29
DECK = 20
GRIP = 4
ROD = 126
RAM = 108
RAIL = (780, 30, 52)
SILL = (92, 268, 16)
BOLT_X = (-370, -115, 115, 370)
PORTS = [(x, y, 22) for x in (-335, -127, 127, 335) for y in (-60, 60)]
HOLES = (
    [(0, 0, 76)]
    + [(x, y, 30) for x, y in GUIDES]
    + [(x, y, 9) for x in BOLT_X for y in (-149, 149)]
    + PORTS
)
MOVING = {"Deck", "Grip", "Rod", "Ram"}
ROUTES = {"Power", "Signal", "Feed", "Branch", "Terminals"}
# Provisional individual mass budgets in kg. The grouped volumes include electronics,
# connectors and mounts. Cable voids have zero mass, harness allowance in the enclosure.
KG = {
    "Rail": 2.85,
    "Beam": 1.6,
    "Bridge": 5.1,
    "Sill": 3.10,
    "Cheek": 0.90,
    "Tray": 0.58,
    "Clamp": 0.36,
    "Cell": 0.730,
    "Wheel": 2,
    "Gear": 1.3,
    "Motor": 1.8,
    "Shaft": 0.14,
    "Bearing": 0.23,
    "Truck": 0.33,
    "Pad": 0.26,
    "LiftDrive": 2.1,
    "LiftGear": 1.65,
    "ScrewCase": 1.65,
    "Bushing": 0.18,
    "Flange": 0.09,
    "Ram": 0.78,
    "Rod": 0.31,
    "Deck": 13.824,
    "Grip": 1.05,
    "MCU": 0.2,
    "IPC": 0.42,
    "Driver": 0.35,
    "Scan": 0.13,
    "Mount": 0.16,
    "IO": 0.45,
    "BMS": 0.38,
    "DCDC": 0.5,
    "LiftCtrl": 0.55,
    "Fuse": 0.8,
    "Marker": 0.1,
    "SideShelf": 0.28,
    "Rim": 4.6,
    "Cover": 2.95,
    "Support": 0.04,
    "Angle": 0.15,
    **dict.fromkeys(ROUTES, 0),
}


def layout(lift, compression):
    """Code, finish, centre, envelope, primitive. Travel order FL, FR, RL, RR."""
    dz = (compression,) * 4 if isinstance(compression, (float, int)) else tuple(compression)
    if len(dz) != 4 or not all(-4 <= d <= 4 for d in dz) or not 0 <= lift <= M01["stroke_mm"]:
        raise ValueError("Motion outside study range")
    for side in (-1, 1):
        yield "Rail", "oxide", (0, 149 * side, 124), RAIL, "rail"
        yield "Beam", "red", (side * 372, 0, 95), (36, 268, 110), "box"
        yield "Cheek", "oxide", (0, side * 128, 98), (92, 12, 104), "box"
        # Two independent eight-cell trays with end restraint and terminal space.
        yield "Tray", "metal", (127 * side, 0, 32), (158, 268, 4), "box"
        for sign in (-1, 1):
            yield "Clamp", "oxide", (127 * side, sign * 127, 92), (158, 14, 116), "box"
        for i in range(8):
            yield "Cell", "bronze", (127 * side, (i - 3.5) * PITCH, 34 + CELL[2] / 2), CELL, "box"
        yield "Terminals", "glass", (127 * side, 0, 138), (150, 232, 16), "box"
        for sign in (-1, 1):
            idx = (0 if sign > 0 else 2) + (0 if side > 0 else 1)
            z = M01["wheel_diameter_mm"] / 2 + dz[idx]
            x = sign * M01["wheelbase_mm"] / 2
            yield (
                "Wheel",
                "rubber",
                (x, side * M01["track_mm"] / 2, z),
                (M01["wheel_diameter_mm"], M01["wheel_width_mm"]),
                "y",
            )
            yield "Gear", "gold", (x, side * 108, z), (60, 44, 60), "box"
            yield "Motor", "red", (x, side * 45, z), (60, 82, 60), "box"
            yield "Shaft", "metal", (x, side * 149, z), (22, 38), "y"
            yield "Bearing", "metal", (x, side * 146, z), (44, 32), "bearing"
            yield "Truck", "oxide", (x, side * 67, z + 35), (66, 126, 10), "box"
            yield "Pad", "rubber", (x, side * 80, (z + 40 + 150) / 2), (60, 84, 150 - z - 40), "box"
        # Sensor and end-panel reserves. Scan is navigation only.
        yield "Mount", "metal", (419 * side, 0, 51), (58, 250, 6), "box"
        yield "Scan", "lens", (421 * side, 0, 89), (50, 50, 70), "box"
        for sign in (-1, 1):
            code = ("IO" if sign > 0 else "Marker") if side > 0 else ("BMS" if sign > 0 else "DCDC")
            yield code, "glass", (416 * side, sign * 80, 94), (44, 78, 80), "box"
        yield "Angle", "metal", (0, side * 159, 75.5), (184, 20, 45), "box"
        yield "SideShelf", "metal", (0, side * 191, 50), (330, 54, 6), "box"
        yield ("Fuse" if side > 0 else "LiftCtrl"), "red", (0, side * 193, 96), (146, 44, 86), "box"
        # Keep the two route volumes separate. Drops pass through the drilled bridge.
        yield (
            ("Power" if side > 0 else "Signal"),
            ("gold" if side > 0 else "lens"),
            (0, 60 * side, 167),
            (700, 18, 18),
            "box",
        )
        for end in (-1, 1):
            yield "Support", "metal", (end * 360, side * 130, 172), (14, 28), "z"
            yield "Branch", "metal", (end * 92, side * 130, 173), (16, 122, 12), "box"
    for x, y, _ in PORTS:
        low = 146 if abs(x) == 127 else 140
        yield "Feed", "gold" if y > 0 else "lens", (x, y, (158 + low) / 2), (16, 158 - low), "z"
    yield "IPC", "lens", (335, 60, 95), (38, 100, 90), "box"
    yield "MCU", "lens", (335, -60, 95), (38, 100, 90), "box"
    for i in range(4):
        yield "Driver", "glass", (-336, (i - 1.5) * 60, 95), (36, 54, 90), "box"
    yield "Sill", "metal", (0, 0, 38), SILL, "box"
    yield "LiftGear", "oxide", (0, 0, 68), (86, 80, 44), "box"
    yield "LiftDrive", "red", (0, 80, 76), (60, 80, 60), "box"
    yield "ScrewCase", "gold", (0, 0, 138), (68, 96), "case"
    yield "Bridge", "metal", (0, 0, 154), PLATE, "plate"
    yield "Rim", "red", (0, 0, 158), (*M01["chassis_mm"][:2], 16), "rim"
    yield "Cover", "red", (0, 0, 188), (810, 346, 4), "cover"
    top = M01["lowered_top_mm"] - GRIP - DECK + lift
    yield "Ram", "metal", (0, 0, top - RAM / 2), (34, RAM), "z"
    for x, y in GUIDES:
        yield "Bushing", "bronze", (x, y, 151), (28, 78), "bush"
        yield "Flange", "gold", (x, y, 161), (42, 6), "flange"
        yield "Rod", "metal", (x, y, top - ROD / 2), (20, ROD), "z"
    yield "Deck", "gold", (0, 0, top + DECK / 2), (L, W, DECK), "box"
    yield "Grip", "rubber", (0, 0, top + DECK + GRIP / 2), (L - 18, W - 18, GRIP), "box"
