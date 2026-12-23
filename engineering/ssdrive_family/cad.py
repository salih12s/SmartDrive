"""FreeCAD envelope model of M-01, its lift and a dedicated four-legged rack."""

import json
import shutil
import sys
import tempfile
from itertools import combinations
from pathlib import Path

import FreeCAD as App
import Part
from study import FAMILY, HERE, M01, M01_TARE, ROOT, cycle

sys.path.insert(0, str(ROOT))
from engineering.revf2.finish import style_freecad, style_step

V, Y, Z = App.Vector, App.Vector(0, 1, 0), App.Vector(0, 0, 1)
PALETTE = json.loads((ROOT / "src/smartdrive_description/config/revf2.json").read_text())["palette"]
OUTPUT = ROOT / "build/ssdrive_family"
OUTPUT.mkdir(parents=True, exist_ok=True)


def box(center, size, radius=0, axis=Z, edge=0):
    shape = Part.makeBox(*size, V(*center) - V(*size) * 0.5)
    if radius:
        edges = [e for e in shape.Edges if abs(e.tangentAt(0).dot(axis)) > 0.99]
        shape = shape.makeFillet(radius, edges)
    if edge:
        edges = [e for e in shape.Edges if abs(e.tangentAt(0).dot(axis)) < 0.01]
        shape = shape.makeFillet(edge, edges)
    return shape


def cylinder(center, radius, length, axis=Z):
    return Part.makeCylinder(radius, length, V(*center) - axis * (length / 2), axis)


def chassis():
    length, width, height = M01["chassis_mm"]
    radius = M01["wheel_diameter_mm"] / 2
    tire = M01["wheel_width_mm"]
    track = M01["track_mm"] / 2
    axle = M01["wheelbase_mm"] / 2
    seat = track - tire / 2 - 8
    roof = height - 46
    skirt = box((0, 0, (roof + 30) / 2), (length - 40, width - 34, roof - 30), 66, edge=6)
    for x in (-axle, axle):
        for side in (-1, 1):
            axis = Y * side
            skirt = skirt.cut(Part.makeCylinder(radius + 9, width, V(x, side * seat, radius), axis))
            yield "Seat", "metal", cylinder((x, side * (seat + 4), radius), 20, 8, Y)
            yield "Tire", "rubber", cylinder((x, side * track, radius), radius, tire, Y)
            face = track + tire / 2
            for name, color, r, offset, depth in (
                ("Rim", "gold", 45, 1.5, 3),
                ("Hub", "oxide", 38, 4, 2),
                ("Cap", "metal", 20, 6.5, 3),
                ("Center", "red", 13, 9, 2),
            ):
                yield name, color, cylinder((x, side * (face + offset), radius), r, depth, Y)
    yield "Lower housing", "red", skirt
    yield "Bumper", "rubber", box((0, 0, roof + 8), (length, width, 16), 84, edge=5)
    yield "Trim", "gold", box((0, 0, roof + 18), (length - 10, width - 10, 4), 82, edge=1)
    yield "Cover", "red", box((0, 0, height - 13), (length - 24, width - 22, 26), 76, edge=9)
    # Placeholder for the forward sensor package. It stays inside the bumper.
    X = V(1, 0, 0)
    nose = length / 2 - 20
    yield "Visor", "glass", box((nose + 5, 0, 89), (10, 276, 65), 30, X, 4)
    for side in (-1, 1):
        yield "Light", "lamp", box((nose + 11, side * 90, 89), (2, 64, 9), 4, X)
        for i in range(7):
            yield (
                "Vent",
                "oxide",
                box((-150 + i * 12, side * (width / 2 - 16), 88), (5, 2, 48), 2, Y),
            )
        yield "Marker", "gold", box((143, side * (width / 2 - 16), 89), (44, 2, 9), 4, Y)
    for y in (-32, 0, 32):
        yield "Bezel", "bronze", cylinder((nose + 11, y, 89), 13, 2, X)
        yield "Lens", "lens", cylinder((nose + 13, y, 89), 10, 2, X)


def platform(top):
    length, width = M01["platform_mm"]
    base = M01["chassis_mm"][2]
    for x in (-length / 3, length / 3):
        for y in (-width / 3, width / 3):
            yield "Guide", "oxide", cylinder((x, y, base + 6), 37, 12)
            # Variable exposed length only. No actuator or transmission is specified.
            h = top - 16 - base - 12
            yield "Post", "metal", cylinder((x, y, base + 12 + h / 2), 25, h)
    yield "Lift deck", "gold", box((0, 0, top - 10), (length, width, 12), 35, edge=3)
    yield "Grip", "rubber", box((0, 0, top - 2), (length - 18, width - 18, 4), 28, edge=1)


def rack(bottom):
    length, width = FAMILY["M"]["carrier_mm"]
    h, foot = M01["rack_underside_mm"], M01["rack_foot_mm"]
    thick = M01["rack_top_thickness_mm"]
    z = bottom + h + thick / 2
    for y in (-(width - foot) / 2, (width - foot) / 2):
        for x in (-(length - foot) / 2, (length - foot) / 2):
            yield "Foot", "rubber", box((x, y, bottom + 4), (foot, foot, 8), 4)
            yield "Leg", "metal", box((x, y, bottom + (h + 8) / 2), (foot, foot, h - 8), 4)
        yield "Rail", "metal", box((0, y, z), (length, foot, thick), 4)
    for i in range(-4, 5):
        x = i * (length - foot) / 8
        yield "Slat", "metal", box((x, 0, z), (foot, width - 2 * foot, thick))


def validate(parts, *, floor_z=0, checked=None):
    # Only use checked while all immutable input shapes remain alive.
    if checked is None:
        checked = set()
    for label, _, shape in parts:
        if shape.BoundBox.ZMin < floor_z - 1e-5:
            raise ValueError(("Below floor", label))
        if id(shape) in checked:
            continue
        if not shape.isValid() or len(shape.Solids) != 1:
            raise ValueError(label)
        checked.add(id(shape))
    for (name, _, a), (other, _, b) in combinations(parts, 2):
        key = (id(a), id(b))
        if key in checked:
            continue
        checked.add(key)
        p, q = a.BoundBox, b.BoundBox
        if all(
            min(getattr(p, k + "Max"), getattr(q, k + "Max"))
            - max(getattr(p, k + "Min"), getattr(q, k + "Min"))
            > 1e-5
            for k in "XYZ"
        ):
            overlap = a.common(b).Volume
            if overlap > 0.001:
                raise ValueError((name, other, overlap))


def export(parts, target=HERE / "SSDrive_M01.FCStd"):
    doc = App.newDocument(target.stem)
    colors = []
    for i, (label, color, shape) in enumerate(parts, 1):
        obj = doc.addObject("Part::Feature", "Part")
        obj.Label, obj.Shape = f"{i:02} {label}", shape
        colors.append((obj.Name, color))
    doc.recompute()
    with tempfile.TemporaryDirectory() as folder:
        cad = Path(folder) / target.name
        step = cad.with_suffix(".step")
        doc.saveAs(str(cad))
        style_freecad(cad, colors, PALETTE)
        Part.export(doc.Objects, str(step))
        style_step(step, [color for _, color in colors], PALETTE)
        if len(Part.read(str(step)).Solids) != len(parts):
            raise ValueError("STEP solid count mismatch")
        shutil.copyfile(cad, target)
        shutil.copyfile(step, target.with_suffix(".step"))


def preview(name, parts):
    meshes = []
    for label, color, shape in parts:
        vertices, faces = shape.tessellate(0.3)
        meshes.append([label, PALETTE[color], [tuple(v) for v in vertices], faces])
    (OUTPUT / f"{name}.json").write_text(json.dumps(meshes))


if __name__ == "__main__":
    body = list(chassis())
    bounds = Part.makeCompound([shape for _, _, shape in body]).optimalBoundingBox(False)
    for size, expected in zip((bounds.XLength, bounds.YLength, bounds.ZLength), M01["chassis_mm"]):
        if abs(size - expected) > 1e-4:
            raise ValueError(("Chassis envelope mismatch", size, expected))
    for pose in cycle(M01_TARE):
        phase = pose["phase"]
        if phase not in ("under_rack", "contact", "lift"):
            continue
        robot = body + list(platform(pose["deck_z_mm"]))
        carrier = list(rack(pose["foot_z_mm"]))
        validate(robot + carrier)
        grip = next(shape for label, _, shape in robot if label == "Grip")
        slats = Part.makeCompound([shape for label, _, shape in carrier if label == "Slat"])
        gap = grip.distToShape(slats)[0]
        expected = max(0, M01["rack_underside_mm"] - pose["deck_z_mm"])
        if abs(gap - expected) > 1e-5:
            raise ValueError((phase, gap, expected))
        print(phase, len(robot + carrier), "solids, gap (mm)", gap, flush=True)
        if phase == "under_rack":
            preview("lowered", robot)
        if phase == "lift":
            preview("lifted", robot + carrier)
            export(robot + carrier)
