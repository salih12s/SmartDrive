"""L02 interface solids. Run using FreeCAD's Python."""

import json
from pathlib import Path

import FreeCAD as App
import Part

if __package__:
    from .transmission import R, r, station, tangent
else:
    from transmission import R, r, station, tangent

ROOT = Path(__file__).resolve().parent
vec = App.Vector


def box(x, y, z, a, b, h):
    return Part.makeBox(a, b, h, vec(x - a / 2, y - b / 2, z))


def cyl(x, y, z, r, h):
    return Part.makeCylinder(r, h, vec(x, y, z))


def axial(x, y, z, r, b):
    return Part.makeCylinder(r, b, vec(x, y - b / 2, z), vec(0, 1, 0))


def belt_region(x, k, outset):
    mx, mz, c, _, _ = station(x, k)
    (u, v), (w, t) = tangent(x, k)
    U, V = (mx - x) / c, (mz - 100) / c

    def point(cx, z, radius, a, b):
        return vec(cx + a * (radius + outset), k * 143 - 7.5, z + b * (radius + outset))

    A, B, C = [point(x, 100, R, a, b) for a, b in ((u, v), (-U, -V), (w, t))]
    D, E, F = [point(mx, mz, r, a, b) for a, b in ((w, t), (U, V), (u, v))]
    edges = [
        Part.Arc(A, B, C).toShape(),
        Part.makeLine(C, D),
        Part.Arc(D, E, F).toShape(),
        Part.makeLine(F, A),
    ]
    return Part.Face(Part.Wire(edges)).extrude(vec(0, 15, 0))


def assembly(s):
    for k in (-1, 1):
        yield "Dock", box(0, k * 395, 415, 1200, 50, 40)
        for x in (-460, 460):
            yield "Leg", box(x, k * 395, 0, 80, 50, 415)
        yield "Rail", box(0, k * 200, 145, 1200, 70, 90).cut(box(0, k * 200, 151, 1202, 58, 78))
        for x in (-435, 0, 435):
            bore = axial(x, k * 220, 100, 15, 190)
            yield "Shaft", axial(x, k * 216, 100, 15, 182)
            yield (
                "Wheel",
                axial(x, k * 277, 100, 100, 50).fuse(axial(x, k * 277, 100, 30, 60)).cut(bore),
            )
            mx, mz, *_ = station(x, k)
            yield "GearmotorEnvelope", box(mx, k * 54.5, mz - 45, 90, 137, 90)
            pin = axial(mx, k * 142, mz, 7.5, 38)
            yield "Pin", pin
            yield "MotorFlange", box(mx, k * 125.5, mz - 45, 90, 5, 90).cut(pin)
            yield "Pinion", axial(mx, k * 143, mz, r, 20).cut(pin)
            yield "Pulley", axial(x, k * 143, 100, R, 20).cut(bore)
            yield "BeltEnvelope", belt_region(x, k, 3).cut(belt_region(x, k, 0))
            for y in (175, 225):
                bearing = axial(x, k * y, 100, 36, 19)
                yield "Bearing", bearing.cut(bore)
                yield "Seat", box(x, k * y, 55, 90, 19, 90).cut(bearing)
        x = k * 305
        plate = box(x, 0, 235, 160, 470, 20)
        for side in (-1, 1):
            y = 105 * side
            plate = plate.cut(box(x, y, 234, 60, 60, 22))
            body = box(x, y - 10 * side, 255, 85, 128, 74)
            for dx in (-35, 35):
                for dy in (-46, 66):
                    tool = cyl(x + dx, y - side * dy, 234, 4.25, 97)
                    plate = plate.cut(tool)
                    body = body.cut(tool)
            yield "Jack", body
            for sign in (-1, 1):
                yield (
                    "Input",
                    Part.makeCylinder(
                        7, 27.5, vec(x + sign * 42.5, y - side * 32, 292), vec(sign, 0, 0)
                    ),
                )
            yield "Tube", box(x, y, 59, 50, 50, 196)
            yield "Collar", cyl(x, y, 329, 19.5, 16)
            yield "Screw", cyl(x, y, 345, 10, 22 + s).fuse(cyl(x, y, 367 + s, 7, 20))
            yield "Socket", cyl(x, y, 367 + s, 25, 29).cut(cyl(x, y, 367 + s, 7, 20))
        yield "Bridge", plate
    yield "Table", box(0, 0, 396 + s, 1060, 700, 20)
    yield "Pad", box(0, 0, 416 + s, 1040, 690, 4)
    z = max(455, 420 + s)
    for y, w in ((-350, 100), (0, 145), (350, 100)):
        yield "Runner", box(0, y, z, 1200, w, 22)
        for x in (-527.5, 0, 527.5):
            yield "Block", box(x, y, z + 22, 145, w, 78)
    for x in (-527.5, 0, 527.5):
        yield "Stringer", box(x, 0, z + 100, 145, 800, 22)
    for y in (-327.5, -163, 0, 163, 327.5):
        yield "Board", box(0, y, z + 122, 1200, 100 if abs(y) == 163 else 145, 22)


def run():
    states = []
    for stroke in (0, 35, 70):
        items = list(assembly(stroke))
        for i, (name, p) in enumerate(items):
            assert p.isValid() and p.Volume > 0
            for other, q in items[:i]:
                if p.BoundBox.intersect(q.BoundBox):
                    assert p.common(q).Volume < 1e-4, (stroke, name, other)
        states.append({"stroke_mm": stroke, "solids": len(items), "collisions": 0})
    doc = App.newDocument("L02")
    for name, p in items:
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = p
    doc.recompute()
    dest = str(ROOT / "SSDrive_L02.step")
    Part.export(doc.Objects, dest)
    assert len(Part.read(dest).Solids) == len(items)
    (ROOT / "geometry.json").write_text(json.dumps(states, indent=2) + "\n")


if __name__ == "__main__":
    run()
