"""Build the SSDrive RevF2 exterior and rolling chassis with FreeCAD (mm)."""
from collections import defaultdict
from itertools import combinations
import json
import math
import shutil
import tempfile
from pathlib import Path

import FreeCAD as App
import Import
import MeshPart
import Part

from finish import style_freecad, style_step

here = Path(__file__).resolve().parent
description = here.parents[1] / "src/smartdrive_description"
spec = json.loads((description / "config/revf2.json").read_text())
palette = spec["palette"]
half_base = spec["wheelbase_mm"] / 2
half_track = spec["track_mm"] / 2
radius = spec["radius_mm"]
width = spec["width_mm"]
V = App.Vector
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
origin = V()
source = App.newDocument("RevF1")
with tempfile.TemporaryDirectory() as folder:
    # Local staging keeps the STEP reader from making many small UNC requests.
    step_file = Path(folder) / "source.step"
    shutil.copyfile(here.parent / "revf1/source/SD-V1_RevF1_Integrated.step", step_file)
    Import.insert(str(step_file), source.Name)
original = {o.Label: o.Shape for o in source.Objects if o.Label in
            ("Left_WheelTire_REF", "Left_WheelHub_Keyway_Recess")}
doc = App.newDocument("SSDrive_RevF2")
parts = []
meshes = defaultdict(list)
centres = {}


def add(label, color, shape, link="body"):
    assert shape.isValid() and len(shape.Solids) == 1, label
    obj = doc.addObject("Part::Feature", label)
    obj.Label = f"{link} / {label} {len(parts) + 1:03}"
    obj.Shape = shape
    parts.append((obj, color))
    # All four wheels use one local mesh, with +Y outward. The right wheels
    # rotate 180 degrees about Z in the visual frame only.
    if link in ("body", "front_left"):
        group = "body" if link == "body" else "wheel"
        center = V(0, 0, radius) if group == "body" else centres[link]
        local = shape.copy()
        local.translate(-center)
        meshes[group, color].append(local)


def rounded(center, dims, fillet=0, axis=Z, edge=0):
    shape = Part.makeBox(*dims, V(*center) - V(*dims) * 0.5)
    if fillet:
        edges = [e for e in shape.Edges if abs(e.tangentAt(0).dot(axis)) > 0.99]
        shape = shape.makeFillet(fillet, edges)
    if edge:
        shape = shape.makeFillet(edge, [e for e in shape.Edges if abs(e.tangentAt(0).dot(axis)) < .01])
    return shape


def block(name, color, center, dims, fillet=0, axis=Z, edge=0):
    add(name, color, rounded(center, dims, fillet, axis, edge))


def disk(name, color, center, r, h, axis, link="body"):
    add(name, color, Part.makeCylinder(r, h, V(*center) - axis * (h / 2), axis), link)


# The old central carrier, belt drive, caster plates and forks are deliberately
# excluded. These are new envelope solids, with no implied gearbox design.
inner = half_track - width / 2
seat = inner - 11.5
arch = radius + 12
block("BasePlate", "metal", (0, 0, 99), (720, 2 * seat, 8), 30)
for s in (-1, 1):
    block("LongitudinalRail", "oxide", (0, s * 181, 75), (2 * half_base - 80, 55, 40))
for axle, x in (("front", half_base), ("rear", -half_base)):
    block("Crossmember", "oxide", (x, 0, 71), (80, 2 * seat, 48), 5, Y)
    for side, s in (("left", 1), ("right", -1)):
        link = axle + "_" + side
        centres[link] = V(x, s * half_track, radius)
        disk("BearingSeat", "metal", (x, s * (seat + inner) / 2, radius), 14, inner - seat, Y)
        for name, color in (("Left_WheelTire_REF", "rubber"), ("Left_WheelHub_Keyway_Recess", "red")):
            shape = original[name].copy()
            shape.translate(V(-10, -260, -80))
            if s < 0:
                shape.rotate(origin, Z, 180)
            shape.translate(centres[link])
            add("Tire" if color == "rubber" else "Hub", color, shape, link)
            if color == "rubber":
                b = shape.BoundBox
                assert abs(b.ZMin) < 1e-5 and abs(b.YLength - width) < 1e-5
        face = half_track + width / 2
        for name, color, r, offset, h in [
            ("Rim", "gold", 43, 1, 2), ("Recess", "oxide", 36, 2.5, 1),
            ("HubCap", "red", 21, 4, 2), ("EndCap", "gold", 13, 6, 2),
        ]:
            disk(name, color, (x, s * (face + offset), radius), r, h, Y, link)
        for i in range(6):
            a = i * math.pi / 3
            disk("Bolt", "metal", (x + 29 * math.cos(a), s * (face + 4), radius + 29 * math.sin(a)),
                 3.5, 2, Y, link)

# Blind pockets keep a continuous 7 mm outer wall over the wheels.
# The lower edge leaves the bottom 39 mm of each tire exposed.
wall = 368
skirt = rounded((0, 0, 110.5), (918, 750, 143), 95, edge=7)
skirt = skirt.cut(Part.makeBox(720, 2 * seat, 103, V(-360, -seat, 0)))
for x in (-half_base, half_base):
    for sign in (-1, 1):
        pocket = Part.makeCylinder(arch, wall - seat, V(x, sign * seat, radius), Y * sign)
        skirt = skirt.cut(pocket)
add("WheelArchSkirt", "oxide", skirt)
block("Bumper", "rubber", (0, 0, 193), (966, 795, 22), 149, edge=6)
block("BumperInlay", "gold", (0, 0, 207), (957, 786, 6), 144, edge=2)
block("Housing", "red", (0, 0, 276), (936, 768, 132), 135, edge=24)
block("Deck", "gold", (0, 0, 344.5), (*spec["deck_mm"], 5), 99, edge=2)
block("Grip", "rubber", (-75, 0, 348), (*spec["grip_mm"], 2), 68, edge=.8)
for i in range(-7, 8):
    block("Tread", "rubber", (-75, i * 40, 349.6), (536, 11, 1.2), 5, edge=.5)
for s in (-1, 1):
    for x in (-half_base, half_base):
        block("WheelShield", "oxide", (x, s * 377, 111), (186, 4, 126), 32, Y, 1.6)
        for dx in (-68, 68):
            disk("ShieldScrew", "metal", (x + dx, s * 380, 112), 4, 2, Y)
        block("Reflector", "bronze", (x, s * 379.6, 112), (72, 1.2, 7), 3.4, Y)
    for i in range(9):
        block("Vent", "oxide", (-287 + i * 13, s * 384.4, 274), (6, .8, 42), 2.9, Y)
    letters = Part.makeWireString("SSDrive", "C:/Windows/Fonts/", "arialbd.ttf", 44)
    for wires in letters:
        glyph = Part.makeFace(wires, "Part::FaceMakerCheese").extrude(Z * .7)
        glyph.rotate(origin, X, 90)
        if s > 0:
            glyph.rotate(origin, Z, 180)
        glyph.translate(V(36 + s * 110, s * 384, 254))
        for solid in glyph.Solids:
            add("SSDrive", "gold", solid)
    block("RearContact", "bronze", (-470, s * 112, 272), (4, 50, 30), 8, X, 1.5)
    for y in (-300, 300):
        disk("DeckBolt", "metal", (s * 336, y, 349.6 if s < 0 else 347.6), 5, 1.2, Z)
block("SensorVisor", "glass", (476.5, 0, 274), (17, 486, 62), 30, X, 7)
for s in (-1, 1):
    block("Headlight", "lamp", (485.8, s * 154, 274), (1.6, 134, 8), 3.9, X, .6)
for y in (-37, 0, 37):
    disk("CameraBezel", "bronze", (486, y, 274), 14 if y == 0 else 11, 2, X)
    disk("Optic", "glass", (487.75, y, 274), 12 if y == 0 else 9, 1.5, X)
    disk("Lens", "lens", (spec["camera_x_mm"] - .25, y, 274), 9 if y == 0 else 6, .5, X)
for name, color, z, r, h in [
    ("LidarSeat", "oxide", 352, 51, 10), ("LidarBase", "red", 364, 43, 14),
    ("LidarRing", "bronze", 373, 42, 4), ("ScanWindow", "glass", 391, 39, 32),
    ("LidarTrim", "gold", 409, 42, 4), ("LidarCap", "red", 415, 42, 8),
]:
    disk(name, color, (spec["lidar_x_mm"], 0, z), r, h, Z)

doc.recompute()
assert half_track + width / 2 + 7 < wall, "Wheel cap protrudes beyond the skirt"
assert arch > radius and inner > seat
tires = [obj.Shape for obj, _ in parts if " / Tire " in obj.Label]
assert len(tires) == 4
for tire in tires:
    clearance = tire.distToShape(skirt)[0]
    assert clearance >= min(arch - radius, inner - seat) - 1e-5, clearance

# Test the nominal, stationary solids. Shared faces are allowed.
for (a, _), (b, _) in combinations(parts, 2):
    p, q = a.Shape.BoundBox, b.Shape.BoundBox
    if all(min(getattr(p, k+"Max"), getattr(q, k+"Max")) -
           max(getattr(p, k+"Min"), getattr(q, k+"Min")) > 1e-5 for k in "XYZ"):
        overlap = a.Shape.common(b.Shape).Volume
        if overlap > 0.001:
            raise ValueError((a.Label, b.Label, overlap))

cad = here / "SSDrive_RevF2.FCStd"
step = cad.with_suffix(".step")
with tempfile.TemporaryDirectory() as folder:
    saved = Path(folder) / cad.name
    doc.saveAs(str(saved))
    style_freecad(saved, [(obj.Name, color) for obj, color in parts], palette)
    shutil.copyfile(saved, cad)
Part.export([obj for obj, _ in parts], str(step))
style_step(step, [color for _, color in parts], palette)
assert len(Part.read(str(step)).Solids) == len(parts)

for group in ("body", "wheel"):
    for color in spec[group]:
        shapes = meshes[group, color]
        assert shapes, (group, color)
        target = description / f"meshes/revf2/{group}_{color}.obj"
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open("w", newline="\n") as f:
            f.write("# SSDrive RevF2, link-local metres\n")
            offset = 1
            for shape in shapes:
                # Limit the triangle count on the small rolled edges in the six-robot scene.
                if group == "wheel":
                    vertices, triangles = shape.tessellate(.45)
                else:
                    vertices, triangles = MeshPart.meshFromShape(
                        Shape=shape, LinearDeflection=.18, AngularDeflection=.24, Relative=False
                    ).Topology
                for v in vertices:
                    f.write("v %.6f %.6f %.6f\n" % tuple(c / 1000 for c in v))
                for a, b, c in triangles:
                    f.write(f"f {a+offset} {b+offset} {c+offset}\n")
                offset += len(vertices)
print("SSDrive RevF2", len(parts), "solids", centres, flush=True)
