"""FreeCAD 1.1 • mm. Simplified mating envelopes in SSDrive floor coordinates."""

import json
from pathlib import Path

import FreeCAD as App
import Part

V = App.Vector
here = Path(__file__).resolve().parent
stroke = json.loads((here.parents[1] / "m01.json").read_text())["stroke_mm"]
if stroke != 55:
    raise ValueError("Recheck travel, overrun and guide spacing")


def box(x, y, z, w, d, h):
    return Part.makeBox(w, d, h, V(x - w / 2, y - d / 2, z))


def cyl(r, z, h):
    return Part.makeCylinder(r, h, V(0, 0, z))


def motor(x, L, r):
    return Part.makeCylinder(r, L, V(x, 32, 407), V(1, 0, 0))


def parts(u):
    # base + vertical web pair + mounting plate
    yield box(0, 0, 220, 640, 400, 8)
    for s in (-1, 1):
        yield box(0, 85 * s, 228, 110, 12, 130)
    plate = box(0, 0, 358, 110, 190, 12).cut(box(0, 0, 357, 60, 60, 14))
    for x in (-35, 35):
        for y in (-46, 66):
            plate = plate.cut(Part.makeCylinder(4.25, 14, V(x, y, 357)))
    yield plate
    yield box(0, 0, 231, 50, 50, 139)
    yield box(0, 10, 370, 85, 128, 74)
    yield cyl(30, 444, 16)
    yield cyl(10, 460, 27 + u)
    yield cyl(7, 487 + u, 20)
    yield cyl(26, 487 + u, 23).cut(cyl(7, 486 + u, 21))
    yield motor(-70, 27.5, 7)
    yield motor(42.5, 27.5, 7)
    yield motor(70, 240, 45)
    for x in (-210, 210):
        for s in (-1, 1):
            yield box(x, 141 * s, 228, 60, 22, 270)
            yield box(x, 92 * s, 240 + u, 60, 16, 270)
            rail = box(x, 108.75 * s, 240 + u, 20, 17.5, 260)
            for j in range(5):
                z = 250 + 60 * j + u
                axis = V(0, -s, 0)
                rail = rail.cut(Part.makeCylinder(3, 19, V(x, 118 * s, z), axis))
                rail = rail.cut(Part.makeCylinder(4.75, 9, V(x, 118 * s, z), axis))
            yield rail
            for center in (347.5, 447.5):
                block = box(x, 117 * s, center - 38.75, 44, 26, 77.5)
                yield block.cut(box(x, 110 * s, center - 40, 20, 15, 80))
    yield box(0, 0, 510 + u, 640, 400, 20)
    yield box(0, 0, 530 + u, 622, 382, 4)


if __name__ == "__main__":
    report = {}
    for u in (0, 27.5, 55):
        elements = list(parts(u))
        for i, a in enumerate(elements):
            if not a.isValid():
                raise ValueError(i)
            for j, b in enumerate(elements[:i]):
                if a.BoundBox.intersect(b.BoundBox) and a.common(b).Volume > 0.001:
                    raise ValueError((i, j, u))
        assembly = Part.makeCompound(elements)
        if u == 0:
            assembly.exportStep(str(here / "module.step"))
        report[u] = {
            "solids": len(assembly.Solids),
            "top_mm": assembly.BoundBox.ZMax,
            "interferences": 0,
        }
    (here / "interference.json").write_text(json.dumps(report, indent=2) + "\n")
