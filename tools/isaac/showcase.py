"""Render a separate RevF1 presentation layer with the Isaac Sim 6.2 RTX renderer."""
import argparse
import asyncio
import json
import time
import traceback
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--scene", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--width", type=int, default=1920)
parser.add_argument("--height", type=int, default=1080)
args = parser.parse_args()

from isaacsim import SimulationApp

app = SimulationApp({"headless": True, "width": args.width, "height": args.height,
                     "renderer": "RayTracedLighting", "multi_gpu": False, "limit_cpu_threads": 8})

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade
import carb
import omni.kit.app
from omni.kit.viewport.utility import get_active_viewport
from isaacsim.core.experimental.utils import stage as stage_utils

ROOT = "/World/Showcase"
LOOKS = ROOT + "/Looks"
TEXTURE = "showcase-wordmark.png"


def material(stage, name, color, metallic=0.0, roughness=0.5):
    mat = UsdShade.Material.Define(stage, f"{LOOKS}/{name}")
    shader = UsdShade.Shader.Define(stage, f"{LOOKS}/{name}/Surface")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metallic)
    mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    return mat, shader


def bind(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat)


def box(stage, name, center, dimensions, mat):
    obj = UsdGeom.Cube.Define(stage, f"{ROOT}/{name}")
    obj.CreateSizeAttr(1.0)
    xform = UsdGeom.Xformable(obj)
    xform.AddTranslateOp().Set(Gf.Vec3d(*center))
    xform.AddScaleOp().Set(Gf.Vec3f(*dimensions))
    bind(obj.GetPrim(), mat)


def wordmark(stage, output):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (768, 192), "#151f2c")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 20, 191), fill="#2563eb")
    bold = ImageFont.truetype("arialbd.ttf", 71)
    regular = ImageFont.truetype("arial.ttf", 27)
    draw.text((55, 28), "SMARTDRIVE", fill="#f1f5f9", font=bold)
    draw.text((62, 120), "SAYDAM TEKNOLOJI   /   REVF1", fill="#a9c3f8", font=regular)
    image.save(output / TEXTURE, optimize=True)
    mat, surface = material(stage, "Wordmark", (0.04, 0.05, 0.07), roughness=0.46)
    reader = UsdShade.Shader.Define(stage, LOOKS + "/Wordmark/UV")
    reader.CreateIdAttr("UsdPrimvarReader_float2")
    reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
    texture = UsdShade.Shader.Define(stage, LOOKS + "/Wordmark/Texture")
    texture.CreateIdAttr("UsdUVTexture")
    texture.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(TEXTURE))
    texture.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), "result")
    texture.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
    surface.GetInput("diffuseColor").ConnectToSource(texture.ConnectableAPI(), "rgb")
    return mat


def decal(stage, name, corners, mat):
    mesh = UsdGeom.Mesh.Define(stage, f"{ROOT}/{name}")
    mesh.CreatePointsAttr(corners)
    mesh.CreateFaceVertexCountsAttr([4])
    mesh.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
    mesh.CreateSubdivisionSchemeAttr("none")
    mesh.CreateDoubleSidedAttr(True)
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, "faceVarying")
    st.Set([(0, 0), (1, 0), (1, 1), (0, 1)])
    bind(mesh.GetPrim(), mat)


def decorate(stage, output):
    style = {
        "anthracite": ((0.046, 0.056, 0.072), 0.38, 0.39),
        "machined_metal": ((0.31, 0.33, 0.36), 0.72, 0.28),
        "rubber": ((0.016, 0.018, 0.022), 0.0, 0.86),
        "anthracite_light": ((0.085, 0.1, 0.12), 0.34, 0.42),
        "petrol_green": ((0.024, 0.097, 0.51), 0.4, 0.37),
    }
    # The wrapper stages disposable copies. Editing this shared layer preserves
    # all instance bindings, including wheel meshes, in the presentation copy.
    material_stage = Usd.Stage.Open(str(output / "robot/payloads/materials.usda"))
    for name, (color, metal, rough) in style.items():
        mat = UsdShade.Material.Get(material_stage, f"/Materials/{name}")
        if not mat:
            raise RuntimeError(f"Missing CAD material: {name}")
        mat.GetInput("diffuseColor").Set(Gf.Vec3f(*color))
        mat.GetInput("metallic").Set(metal)
        mat.GetInput("roughness").Set(rough)
    material_stage.GetRootLayer().Save()

    concrete, _ = material(stage, "Concrete", (0.21, 0.23, 0.25), roughness=0.83)
    seam, _ = material(stage, "ConcreteSeams", (0.105, 0.118, 0.14), roughness=0.9)
    rail, _ = material(stage, "RackSteel", (0.06, 0.11, 0.19), metallic=0.55, roughness=0.35)
    amber, _ = material(stage, "SafetyAmber", (0.82, 0.40, 0.037), roughness=0.65)
    wood, _ = material(stage, "PalletWood", (0.29, 0.16, 0.073), roughness=0.8)
    carton, _ = material(stage, "Kraft", (0.39, 0.243, 0.12), roughness=0.88)
    white, _ = material(stage, "Platinum", (0.83, 0.86, 0.89), roughness=0.54)
    blue, _ = material(stage, "Cobalt", (0.045, 0.17, 0.72), roughness=0.53)
    factory = "/World/Factory"
    bind(stage.GetPrimAtPath(f"{factory}/Floor"), concrete)
    for name in ("RackA", "RackB", "Crate", "EastWall", "SouthWall"):
        # Cutaway inside the standalone presentation layer. Collision still lives in factory.usda.
        UsdGeom.Imageable(stage.GetPrimAtPath(f"{factory}/{name}")).MakeInvisible()
    box(stage, "CutawayEast", (4.5, 0, 0.13), (0.16, 7.2, 0.26), rail)
    box(stage, "CutawaySouth", (0, -3.5, 0.13), (9.0, 0.16, 0.26), rail)
    for idx in range(-4, 5):
        box(stage, f"JointX_{idx + 4}", (idx, 0, 0.005), (0.012, 7.0, 0.008), seam)
    for idx in range(-3, 4):
        box(stage, f"JointY_{idx + 3}", (0, idx, 0.006), (9.0, 0.012, 0.008), seam)
    for i, y in enumerate((-2.83, -1.69)):
        box(stage, f"SafetyLane_{i}", (0, y, 0.014), (8.65, 0.037, 0.01), amber)
    for i in range(7):
        box(stage, f"Crosswalk_{i}", (-0.35, -2.76 + i * 0.166, 0.016), (0.62, 0.086, 0.012), white)
    for n, x in enumerate((0.95, 2.6)):
        for a, dx in enumerate((-0.21, 0.21)):
            for b, dy in enumerate((-1.15, 0, 1.15)):
                box(stage, f"Rack_{n}/Upright_{a}_{b}", (x + dx, 0.75 + dy, 0.675), (0.055, 0.065, 1.35), rail)
        for level in range(3):
            z = 0.16 + level * 0.43
            box(stage, f"Rack_{n}/Deck_{level}", (x, 0.75, z), (0.45, 2.36, 0.05), rail)
            for side, dx in enumerate((-0.23, 0.23)):
                box(stage, f"Rack_{n}/Beam_{level}_{side}", (x + dx, 0.75, z), (0.035, 2.36, 0.07), amber)
            for slot in range(5):
                if (slot + level + n) % 6 == 4:
                    continue
                y = -0.12 + slot * 0.425
                height = 0.16 + 0.045 * (slot % 3)
                box(stage, f"Rack_{n}/Load_{level}_{slot}", (x, y, z + 0.025 + height / 2), (0.36, 0.34, height), carton)
                box(stage, f"Rack_{n}/Tag_{level}_{slot}", (x - 0.184, y, z + 0.09), (0.006, 0.12, 0.055), white)
    for n, (x, y) in enumerate(((-2.45, 0.85), (-3.25, 2.05))):
        for i in range(5):
            box(stage, f"Pallet_{n}/Slat_{i}", (x, y - 0.31 + i * 0.155, 0.08), (0.81, 0.11, 0.11), wood)
        box(stage, f"Pallet_{n}/Load", (x, y, 0.385), (0.74, 0.70, 0.5), carton)
        for i, dx in enumerate((-0.19, 0.19)):
            box(stage, f"Pallet_{n}/Strap_{i}", (x + dx, y, 0.641), (0.035, 0.70, 0.012), rail)
    for n, x in enumerate((-1.5, 1.5)):
        for i, dy in enumerate((-0.33, 0.33)):
            box(stage, f"DockPaint_{n}_{i}", (x, -2.2 + dy, 0.014), (0.87, 0.036, 0.01), blue if n else amber)
    brand = wordmark(stage, output)
    decal(stage, "RoofBrand", [(-0.18, -0.077, 0.351), (0.107, -0.077, 0.351),
                               (0.107, -0.005, 0.351), (-0.18, -0.005, 0.351)], brand)
    decal(stage, "WallBrand", [(-3.4, 3.405, 0.48), (-1.05, 3.405, 0.48),
                               (-1.05, 3.405, 1.068), (-3.4, 3.405, 1.068)], brand)
    dome = UsdLux.DomeLight.Define(stage, ROOT + "/Ambient")
    dome.CreateIntensityAttr(360)
    dome.CreateColorAttr(Gf.Vec3f(0.77, 0.85, 1.0))
    for i, (x, y, power) in enumerate(((-2.6, -3, 650), (2.8, 2.2, 460), (2.0, -1.0, 240))):
        light = UsdLux.RectLight.Define(stage, f"{ROOT}/IndustrialLight_{i}")
        light.CreateIntensityAttr(power)
        light.CreateWidthAttr(2.0)
        light.CreateHeightAttr(1.6)
        light.AddTranslateOp().Set(Gf.Vec3d(x, y, 4.3))
    return sorted(style)


def camera(stage, name, eye, target, focal):
    cam = UsdGeom.Camera.Define(stage, f"{ROOT}/Cameras/{name}")
    matrix = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0, 0, 1))
    cam.AddTransformOp().Set(matrix.GetInverse())
    cam.CreateClippingRangeAttr(Gf.Vec2f(0.025, 100))
    cam.CreateFocalLengthAttr(focal)
    return cam.GetPath()


def main():
    args.output.mkdir(parents=True, exist_ok=True)
    authored = args.scene.with_name("showcase.usda")
    layer = Sdf.Layer.CreateNew(str(authored))
    layer.subLayerPaths = [args.scene.name]
    stage = Usd.Stage.Open(layer)
    stage.GetRootLayer().defaultPrim = "World"
    revised = decorate(stage, args.scene.parent)
    views = {
        "factory": ((6.9, -9.7, 7.8), (0, 0, 0.35), 26),
        "front": ((1.7, 0, 0.38), (0.02, 0, 0.20), 31),
        "side": ((0, -1.8, 0.40), (0, 0, 0.20), 31),
        "isometric": ((1.24, -1.45, 0.93), (0, 0, 0.19), 38),
        "detail": ((0.78, -0.61, 0.59), (0.10, 0, 0.26), 34),
    }
    cameras = {name: camera(stage, name, *values) for name, values in views.items()}
    layer.Save()
    opened, presentation = stage_utils.open_stage(str(authored))
    if not opened:
        raise RuntimeError("Unable to open authored Isaac showcase")
    carb.settings.get_settings().set("/persistent/app/viewport/Viewport/Viewport0/scene/cameras/visible", False)
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate("isaacsim.test.utils", True)
    from isaacsim.test.utils.image_capture import capture_viewport_screenshot_async

    viewport = get_active_viewport()
    if viewport is None:
        raise RuntimeError("Isaac viewport unavailable")
    viewport.set_texture_resolution((args.width, args.height))
    rendered = []
    for name, path in cameras.items():
        if name == "front":
            # Isolate the actual CAD model for product shots. Session-layer
            # visibility leaves the saved factory overview intact.
            with Usd.EditContext(presentation, presentation.GetSessionLayer()):
                UsdGeom.Imageable(presentation.GetPrimAtPath("/World/Factory")).MakeInvisible()
                for prim in Usd.PrimRange(presentation.GetPrimAtPath(ROOT)):
                    if prim.IsA(UsdGeom.Gprim) and prim.GetName() != "RoofBrand":
                        UsdGeom.Imageable(prim).MakeInvisible()
                studio, _ = material(presentation, "StudioFloor", (0.17, 0.20, 0.25), roughness=0.7)
                box(presentation, "StudioFloor", (0, 0, -0.06), (200, 200, 0.12), studio)
        viewport.camera_path = path
        for _ in range(18):
            app.update()
        output = args.output / f"{name}.png"
        task = asyncio.ensure_future(capture_viewport_screenshot_async(str(output), viewport_api=viewport))
        deadline = time.monotonic() + 60
        while not task.done() and time.monotonic() < deadline:
            app.update()
        if not task.done() or not task.result():
            raise RuntimeError(f"Isaac capture failed: {name}")
        rendered.append(output.name)
    (args.output / "showcase.json").write_text(json.dumps({
        "category": "Isaac Sim 6.2 RTX viewport presentation, timeline stopped",
        "material_overrides": revised, "requested_resolution": [args.width, args.height],
        "views": rendered, "passed": len(rendered) == len(views)
    }, indent=2) + "\n", encoding="utf-8", newline="\n")


try:
    main()
except BaseException:
    traceback.print_exc()
    import sys
    sys.stderr.flush()
    app.close(exit_code=1)
    raise
else:
    app.close()
