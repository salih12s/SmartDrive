"""Render the family concepts from their FreeCAD tessellations in Blender."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[1] / "build/ssdrive_family"
WIDTH = json.loads((HERE / "m01.json").read_text())["chassis_mm"][1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 93
scene.view_settings.look = "AgX - Medium High Contrast"
scene.world = bpy.data.worlds.new("Studio")
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.28, 0.32, 0.39, 1)


def aim(obj):
    obj.rotation_euler = (Vector((0, 0, 0.14)) - obj.location).to_track_quat("-Z", "Y").to_euler()


def material(color, metal=0.58, rough=0.29):
    if color not in bpy.data.materials:
        mat = bpy.data.materials.new(color)
        inputs = mat.node_tree.nodes["Principled BSDF"].inputs
        inputs["Base Color"].default_value = [*((v / 255) ** 2.2 for v in bytes.fromhex(color)), 1]
        inputs["Metallic"].default_value = metal
        inputs["Roughness"].default_value = rough
    return bpy.data.materials[color]


bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(material("404952", 0.06, 0.52))
for pos, size, watts, tint in [
    ((1.3, -1.6, 2.4), 2, 150, (1, 0.94, 0.88)),
    ((-0.7, 1.5, 1.7), 1.65, 120, (0.78, 0.9, 1)),
    ((-1.6, -0.7, 1), 1.4, 95, (0.85, 0.9, 1)),
    ((1.1, 0.7, 0.8), 1, 45, (1, 0.87, 0.78)),
]:
    bpy.ops.object.light_add(type="AREA", location=pos)
    lamp = bpy.context.object
    lamp.data.shape, lamp.data.size, lamp.data.energy, lamp.data.color = "DISK", size, watts, tint
    aim(lamp)
bpy.ops.object.camera_add(location=(1.72, -2.62, 1.11))
scene.camera = bpy.context.object
scene.camera.data.lens = 93
aim(scene.camera)
# Printed side marking, outside the mechanical part list.
bpy.ops.object.text_add(
    location=(0.026, -(WIDTH / 2 - 16.9) / 1000, 0.088), rotation=(math.pi / 2, 0, 0)
)
text = bpy.context.object.data
text.body, text.align_x, text.align_y, text.size = "SSDrive M", "CENTER", "CENTER", 0.037
text.materials.append(material("FBCA03"))

internal = "--internal" in sys.argv
variants = "--variants" in sys.argv
poses = ("lowered", "lifted")
if variants:
    poses = ("S01", "L01")
    bpy.context.object.hide_render = True
    scene.camera.data.lens = 84
    scene.camera.location = (2.35, -3.35, 1.83)
    scene.camera.rotation_euler = (
        (Vector((0, 0, 0.265)) - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
    )
if internal:
    poses = ("internal",)
    bpy.context.object.hide_render = True
    scene.camera.location = (1.62, -2.46, 2.45)
    aim(scene.camera)
revc = "--revc" in sys.argv
if revc:
    poses = ("S02", "M09-base", "M09", "L02")
    if "--large" in sys.argv:
        poses = ("L02",)
    bpy.context.object.hide_render = True
for pose in poses:
    if revc:
        height, distance, angle = {
            "M09": (0.23, 1.22, 1.78),
            "M09-base": (0.11, 0.99, 3.45),
            "S02": (0.165, 1.18, 2.25),
            "L02": (0.2, 1.3, 2.48),
        }[pose]
        scene.camera.location = (1.72 * distance, -2.62 * distance, angle)
        scene.camera.rotation_euler = (
            (Vector((0, 0, height)) - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
        )
    objects = []
    for name, color, points, triangles in json.loads((BUILD / f"{pose}.json").read_text()):
        if revc and pose == "M09-base" and name in ("Guard", "Terminals"):
            continue
        if variants and name in ("Dock", "DockPost"):
            continue
        if internal and name in ("Bridge", "Deck", "Grip", "Cover", "Terminals", "Rim"):
            continue
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v / 1000 for v in p) for p in points], [], triangles)
        mesh.update()
        mesh.set_sharp_from_angle(angle=math.radians(36))
        for face in mesh.polygons:
            face.use_smooth = True
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        objects.append(obj)
        rubber = name in ("Tire", "Bumper", "Grip", "Foot", "Wheel", "Pad")
        mesh.materials.append(material(color, 0.03, 0.57) if rubber else material(color))
        bevel = obj.modifiers.new("Edge highlight", "BEVEL")
        bevel.width, bevel.segments, bevel.harden_normals = 0.001, 3, True
    scene.render.filepath = str(
        HERE
        / (
            "m04/internal.jpg"
            if internal
            else f"{pose}.jpg"
            if variants or revc
            else f"m01-{pose}.jpg"
        )
    )
    bpy.ops.render.render(write_still=True)
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
