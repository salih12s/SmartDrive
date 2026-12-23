"""Check two crate placements against the existing RevF2 solids and ROS scan sector."""

import math
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import FreeCAD as App
import Part
from placement import CRATE_X
from study import FAMILY, ROOT

OUTPUT = ROOT / "build/ssdrive_family"
robot = ET.parse(OUTPUT / "s.urdf")
scan = robot.find(".//sensor[@name='scan_2d']/lidar/scan/horizontal")
left = float(scan.findtext("max_angle"))
right = float(scan.findtext("min_angle"))


def xyz(joint):
    origin = robot.find(f"./joint[@name='{joint}']/origin")
    return [float(v) * 1000 for v in origin.get("xyz").split()]


laser_x, laser_y, laser_z = xyz("laser_joint")
laser_z -= xyz("base_footprint_joint")[2]
if laser_y or left != -right:
    raise ValueError("Expected a central lidar with a symmetric scan")


def check(doc, x, length, width, y=0):
    # A flat bottom on the treads, vertical sides up through the scan plane.
    z = doc.Tread.Shape.optimalBoundingBox(False).ZMax
    base = App.Vector(x - length / 2, y - width / 2, z)
    crate = Part.makeBox(length, width, laser_z - z + 1, base)
    grip = doc.Grip.Shape
    mid_z = grip.optimalBoundingBox(False).Center.z
    for u in (-length / 2, length / 2):
        for v in (-width / 2, width / 2):
            if not grip.isInside(App.Vector(x + u, y + v, mid_z), 1e-6, True):
                raise ValueError("Crate projects outside the rounded grip")
    for obj in doc.Objects:
        if obj.Shape.BoundBox.intersect(crate.BoundBox) and obj.Shape.common(crate).Volume > 0.001:
            raise ValueError(f"Crate overlaps {obj.Label}")
    corner = math.atan2(abs(y) + width / 2, x + length / 2 - laser_x)
    print(
        f"S-01 {length} x {width}, x={x:.1f} y={y:.1f} mm, scan above base={laser_z - z:.1f} mm, "
        f"corner={math.degrees(corner):.2f} deg, per-side margin={math.degrees(corner - left):+.2f} deg"
    )


with tempfile.TemporaryDirectory() as folder:
    source = ROOT / "engineering/revf2/SSDrive_RevF2.FCStd"
    copy = Path(folder) / source.name
    shutil.copyfile(source, copy)
    doc = App.openDocument(str(copy))
    length, width = FAMILY["S"]["carrier_mm"]
    check(doc, doc.Grip.Shape.optimalBoundingBox(False).Center.x, length, width)
    check(doc, -150, width, length)
    check(doc, CRATE_X, width, length)
    for dx in (-10, 10):
        for dy in (-10, 10):
            check(doc, CRATE_X + dx, width, length, dy)
    App.closeDocument(doc.Name)
