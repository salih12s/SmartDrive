"""Import the Mission Control model, export Z-up USD and render the CAD preview."""
import math
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
model = root / "mission-control/web/public/models/revf2.glb"
bpy.ops.import_scene.gltf(filepath=str(model), merge_vertices=True)
wheels = [obj for obj in scene.objects if obj.name.endswith("_wheel_link")]
assert len(wheels) == 4
for wheel in wheels:
    assert abs(wheel.matrix_world.translation.z - .08) < 1e-5
for obj in scene.objects:
    if obj.type == "MESH":
        # Keep the common CAD pivots. Round hard edges for studio highlights.
        obj.data.set_sharp_from_angle(angle=math.radians(38))
        for poly in obj.data.polygons:
            poly.use_smooth = True
        bevel = obj.modifiers.new("Edge highlight", "BEVEL")
        bevel.width = 0.0015
        bevel.segments = 3
        bevel.harden_normals = True
        bevel.angle_limit = math.radians(40)
        bevel.use_clamp_overlap = True

usd = root / "assets/isaac/ssdrive_revf2.usdc"
bpy.ops.wm.usd_export(filepath=str(usd), root_prim_path="/SSDrive", export_animation=False,
                      export_materials=True, generate_preview_surface=True)

scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.render.resolution_x = 1440
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.world = bpy.data.worlds.new("Studio")
scene.view_settings.exposure = -.35
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.21, .225, .26, 1)
bpy.ops.mesh.primitive_plane_add(size=200)
floor = bpy.data.materials.new("Slate")
floor_shader = floor.node_tree.nodes["Principled BSDF"].inputs
floor_shader["Base Color"].default_value = (.046, .058, .082, 1)
floor_shader["Roughness"].default_value = .57
bpy.context.object.data.materials.append(floor)


def aim(obj):
    obj.rotation_euler = (Vector((0, 0, .172)) - obj.location).to_track_quat("-Z", "Y").to_euler()


def softbox(position, size, power, color):
    bpy.ops.object.light_add(type="AREA", location=position)
    lamp = bpy.context.object
    lamp.data.shape = "DISK"
    lamp.data.size = size
    lamp.data.energy = power
    lamp.data.color = color
    aim(lamp)


softbox((1.6, -1.3, 2.25), 1.75, 105, (1, .93, .88))
softbox((-.9, 1.4, 1.6), 1.5, 145, (.81, .89, 1))
softbox((-1.7, -.9, .84), 1.35, 78, (.72, .85, 1))
softbox((1.3, .8, .80), 1.18, 42, (1, .91, .81))
bpy.ops.object.camera_add(location=(1.86, -2.85, 1.56))
scene.camera = bpy.context.object
scene.camera.data.lens = 83
aim(scene.camera)
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = str(root / "docs/learning/figures/revf2/SSDrive.png")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(root / "engineering/revf2/SSDrive_RevF2.blend"), compress=True)
bpy.ops.render.render(write_still=True)
