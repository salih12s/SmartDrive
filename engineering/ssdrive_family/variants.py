"""Separate S crate and L raised-station concepts. No M dynamics are transferred."""

import json
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import FreeCAD as App
from cad import FAMILY, HERE, PALETTE, Y, box, cylinder, export, preview, validate
from placement import CRATE_X, DOCK_OPEN, PALLET_GRIP, PLATFORM


def small():
    source = HERE.parent / "revf2/SSDrive_RevF2.FCStd"
    with ZipFile(source) as archive:
        gui = ET.fromstring(archive.read("GuiDocument.xml"))
    colors = {int(rgb + "00", 16): key for key, rgb in PALETTE.items()}
    finishes = {
        vp.get("name"): colors[int(vp.find(".//PropertyColor").get("value"))]
        for vp in gui.findall(".//ViewProvider")
    }
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / source.name
        shutil.copyfile(source, work)
        doc = App.openDocument(str(work))
        parts = [(obj.Name, finishes[obj.Name], obj.Shape.copy()) for obj in doc.Objects]
        z = doc.Tread.Shape.optimalBoundingBox(False).ZMax
        App.closeDocument(doc.Name)
    width, length = FAMILY["S"]["carrier_mm"]
    outer = box((CRATE_X, 0, z + 100), (length, width, 200), 10)
    inner = box((CRATE_X, 0, z + 109), (length - 12, width - 12, 206), 6)
    parts.append(("Crate", "metal", outer.cut(inner)))
    return parts


def large(rise):
    length, width = FAMILY["L"]["carrier_mm"]
    pallet_z = max(335, 300 + rise)
    for side in (-1, 1):
        # Raised fixture supporting the two long edges, clear of the chassis.
        sy = side * (DOCK_OPEN / 2 + 25)
        yield "Dock", "bronze", box((0, sy, 315), (length, 50, 40))
        for x in (-460, 460):
            yield "DockPost", "metal", box((x, sy, 147.5), (80, 50, 295))
        yield "Rail", "oxide", box((0, side * 200, 115), (1200, 70, 150))
        for x in (-435, 0, 435):
            yield "Wheel", "rubber", cylinder((x, side * 277, 100), 100, 64, Y)
            yield "Axle", "metal", cylinder((x, side * 240, 100), 22, 10, Y)
            yield "Hub", "gold", cylinder((x, side * 312, 100), 54, 6, Y)
            yield "HubCap", "red", cylinder((x, side * 317, 100), 36, 4, Y)
        for x in (-360, 360):
            yield "Guide", "bronze", cylinder((x, side * 215, 257), 52, 14)
            yield "Column", "metal", cylinder((x, side * 215, 264 + (12 + rise) / 2), 32, 12 + rise)
    for x in (-500, 0, 500):
        yield "Crossbeam", "oxide", box((x, 0, 115), (90, 330, 150))
    yield "Spine", "metal", box((0, 0, 198), (1200, 470, 16))
    yield "Bumper", "rubber", box((0, 0, 215), (1280, 640, 18), 72, edge=4)
    yield "Hood", "red", box((0, 0, 237), (1260, 620, 26), 65, edge=9)
    yield "Platform", "gold", box((0, 0, 286 + rise), (*PLATFORM, 20), 29, edge=4)
    yield "Grip", "rubber", box((0, 0, 298 + rise), (*PALLET_GRIP, 4), 23)
    # Generic pallet envelope. This is not a certified pallet construction.
    for y in (-width / 2 + 60, 0, width / 2 - 60):
        yield "Runner", "bronze", box((0, y, pallet_z + 10), (length, 120, 20))
        for x in (-length / 2 + 65, 0, length / 2 - 65):
            yield "Block", "bronze", box((x, y, pallet_z + 70), (130, 120, 100))
    for i in range(-3, 4):
        yield "Plank", "bronze", box((0, i * (width - 100) / 6, pallet_z + 132), (length, 100, 24))


def contacts(parts, support, load):
    # Intersect planar faces at the interface. A point or an edge is not a bearing area.
    supports = [p for name, _, p in parts if name.startswith(support)]
    loads = [p for name, _, p in parts if name == load]
    result = []
    for lower in supports:
        z = lower.optimalBoundingBox(False).ZMax
        for upper in loads:
            if abs(upper.optimalBoundingBox(False).ZMin - z) > 1e-5:
                continue
            for a in lower.Faces:
                if abs(a.BoundBox.ZMin - z) > 1e-5:
                    continue
                for b in upper.Faces:
                    if abs(b.BoundBox.ZMax - z) > 1e-5:
                        continue
                    area = a.common(b).Area
                    if area > 1e-4:
                        result.append(round(area, 3))
    return result


if __name__ == "__main__":
    evidence = {}
    parts = small()
    validate(parts)
    areas = contacts(parts, "Tread", "Crate")
    if len(areas) != 15:
        raise ValueError(("S crate contact", areas))
    evidence["S_tread_mm2"] = areas
    for rise in (0, 35, 70):
        candidate = list(large(rise))
        validate(candidate)
        areas = contacts(candidate, "Grip", "Runner")
        dock = contacts(candidate, "Dock", "Runner")
        if len(areas) != (3 if rise >= 35 else 0) or len(dock) != (2 if rise <= 35 else 0):
            raise ValueError(("L pallet contact", rise, areas, dock))
        evidence[f"L_{rise}"] = {"platform_mm2": areas, "station_mm2": dock}
    for family, assembly in [("S01", parts), ("L01", candidate)]:
        export(assembly, HERE / f"SSDrive_{family}.FCStd")
        preview(family, assembly)
        print(family, len(assembly), flush=True)
    (HERE / "contacts.json").write_text(json.dumps(evidence, indent=2) + "\n")
