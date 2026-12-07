"""Author a small RevF1 PhysX factory USD using Isaac's bundled USD Python.

Run it with Isaac Sim 6.2 python.bat on Windows after import_revf1.ps1
has produced a final robot USD.
"""
import argparse
from pathlib import Path

from isaacsim import SimulationApp

simulation_app = SimulationApp({"headless": True, "width": 640, "height": 360})

from pxr import Gf, PhysxSchema, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade


def material(stage, name, static, dynamic):
    item = UsdShade.Material.Define(stage, f"/World/Materials/{name}")
    physics = UsdPhysics.MaterialAPI.Apply(item.GetPrim())
    physics.CreateStaticFrictionAttr(static)
    physics.CreateDynamicFrictionAttr(dynamic)
    physics.CreateRestitutionAttr(0.0)
    PhysxSchema.PhysxMaterialAPI.Apply(item.GetPrim()).CreateFrictionCombineModeAttr("average")
    return item


def box(stage, name, xyz, size, color, surface, moving=False):
    cube = UsdGeom.Cube.Define(stage, f"/World/Factory/{name}")
    cube.CreateSizeAttr(1.0)
    cube.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    form = UsdGeom.Xformable(cube.GetPrim())
    move = form.AddTranslateOp()
    move.Set(Gf.Vec3d(*xyz))
    form.AddScaleOp().Set(Gf.Vec3f(*size))
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(
        surface, UsdShade.Tokens.weakerThanDescendants, "physics"
    )
    if moving:
        body = UsdPhysics.RigidBodyAPI.Apply(cube.GetPrim())
        body.CreateKinematicEnabledAttr(True)
        UsdPhysics.MassAPI.Apply(cube.GetPrim()).CreateMassAttr(12.0)
        # A slow cart crossing the south corridor twice. Physics uses kinematic
        # motion; no teleports are injected by the ROS navigation stack.
        for time_code in range(0, 121, 5):
            phase = (time_code % 30) / 30.0
            x = -1.4 + 2.8 * (1.0 - abs(2.0 * phase - 1.0))
            move.Set(Gf.Vec3d(x, -1.35, xyz[2]), Usd.TimeCode(time_code * 60))
    return cube


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot-usd", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    robot_usd = args.robot_usd.resolve()
    output = args.output.resolve()
    if not robot_usd.is_file():
        parser.error(f"Final imported robot USD missing: {robot_usd}")
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Usd.Stage.CreateNew(str(output))
    if not stage:
        raise RuntimeError(f"Unable to create USD stage: {output}")
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.SetTimeCodesPerSecond(60.0)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(7200)
    world = UsdGeom.Xform.Define(stage, "/World")
    stage.SetDefaultPrim(world.GetPrim())
    physics = UsdPhysics.Scene.Define(stage, "/World/PhysicsScene")
    physics.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
    physics.CreateGravityMagnitudeAttr(9.81)
    PhysxSchema.PhysxSceneAPI.Apply(physics.GetPrim())
    UsdGeom.Xform.Define(stage, "/World/Factory")
    UsdGeom.Scope.Define(stage, "/World/Materials")
    ground = material(stage, "GroundGrip", 1.2, 1.0)
    wheel = material(stage, "WheelRubber", 1.15, 1.0)
    caster = material(stage, "CasterRubber", 0.02, 0.01)
    other = material(stage, "Industrial", 0.6, 0.5)
    box(stage, "Floor", (0, 0, -0.05), (10, 8, 0.1), (0.32, 0.35, 0.38), ground)
    walls = [
        ("EastWall", (4.5, 0, 0.6), (0.16, 7.2, 1.2)),
        ("WestWall", (-4.5, 0, 0.6), (0.16, 7.2, 1.2)),
        ("NorthWall", (0, 3.5, 0.6), (9, 0.16, 1.2)),
        ("SouthWall", (0, -3.5, 0.6), (9, 0.16, 1.2)),
    ]
    for name, xyz, size in walls:
        box(stage, name, xyz, size, (0.23, 0.43, 0.47), other)
    for name, x in (("RackA", 0.95), ("RackB", 2.6)):
        box(stage, name, (x, 0.75, 0.675), (0.42, 2.3, 1.35), (0.13, 0.31, 0.57), other)
    box(stage, "Crate", (-2.45, 0.85, 0.325), (0.75, 0.72, 0.65), (0.66, 0.42, 0.19), other)
    box(stage, "LoadingDockA", (-3.4, -2.5, 0.04), (1.2, 0.8, 0.08), (0.8, 0.57, 0.16), other)
    box(stage, "LoadingDockB", (3.4, -2.5, 0.04), (1.2, 0.8, 0.08), (0.8, 0.57, 0.16), other)
    box(stage, "LowObstacle", (-1.6, -0.7, 0.045), (0.45, 0.45, 0.09), (0.8, 0.2, 0.14), other)
    box(stage, "MovingCart", (0, -1.35, 0.35), (0.45, 0.55, 0.7), (0.84, 0.27, 0.18), other, moving=True)
    robot = UsdGeom.Xform.Define(stage, "/World/Robot")
    robot.GetPrim().GetReferences().AddReference(str(Path(robot_usd).relative_to(output.parent)).replace("\\", "/"))
    variant = robot.GetPrim().GetVariantSets().GetVariantSet("Physics")
    if not variant.IsValid() or "physx" not in variant.GetVariantNames():
        raise RuntimeError("Imported robot has no PhysX variant")
    variant.SetVariantSelection("physx")
    UsdGeom.Xformable(robot.GetPrim()).AddTranslateOp().Set(Gf.Vec3d(0, 0, 0.08))
    camera = UsdGeom.Camera.Define(
        stage, "/World/Robot/Geometry/base_link/camera_link/camera_optical_frame/RGB")
    # USD camera looks down -Z and uses +Y as up; ROS optical uses +Z and -Y.
    UsdGeom.Xformable(camera.GetPrim()).AddOrientOp().Set(Gf.Quatf(0, 1, 0, 0))
    camera.CreateFocalLengthAttr(24.0)
    camera.CreateHorizontalApertureAttr(20.955)
    camera.CreateVerticalApertureAttr(11.785)
    overview = UsdGeom.Camera.Define(stage, "/World/OverviewCamera")
    view = UsdGeom.Xformable(overview.GetPrim())
    view.AddTranslateOp().Set(Gf.Vec3d(0, -3.0, 1.4))
    # USD -Z viewing direction; +68 deg around X looks into the factory.
    view.AddOrientOp().Set(Gf.Quatf(0.82903755, 0.5591929, 0, 0))
    overview.CreateFocalLengthAttr(24.0)
    overview.CreateHorizontalApertureAttr(30.0)
    overview.CreateVerticalApertureAttr(16.875)
    light = UsdLux.DistantLight.Define(stage, "/World/KeyLight")
    light.CreateIntensityAttr(600.0)
    light.CreateAngleAttr(0.5)
    body_joints = {}
    articulation_roots = []
    collision_count = 0
    for prim in stage.Traverse():
        if prim.HasAPI(UsdPhysics.ArticulationRootAPI):
            articulation_roots.append(str(prim.GetPath()))
            PhysxSchema.PhysxArticulationAPI.Apply(prim)
            prim.CreateAttribute("physxArticulation:enabledSelfCollisions",
                                 Sdf.ValueTypeNames.Bool).Set(False)
            PhysxSchema.PhysxRigidBodyAPI.Apply(prim)
            prim.CreateAttribute("physxRigidBody:solverPositionIterationCount",
                                 Sdf.ValueTypeNames.Int).Set(16)
            prim.CreateAttribute("physxRigidBody:solverVelocityIterationCount",
                                 Sdf.ValueTypeNames.Int).Set(4)
        if prim.HasAPI(UsdPhysics.CollisionAPI):
            collision_count += 1
            path = str(prim.GetPath()).lower()
            if "/robot/" in path and "wheel" in path:
                UsdShade.MaterialBindingAPI.Apply(prim).Bind(
                    caster if "support_wheel" in path else wheel,
                    UsdShade.Tokens.weakerThanDescendants, "physics"
                )
        name = prim.GetName()
        if name in ("left_wheel_joint", "right_wheel_joint", "front_caster_swivel_joint",
                    "rear_caster_swivel_joint", "front_support_wheel_joint", "rear_support_wheel_joint"):
            body_joints[name] = prim
    if not articulation_roots:
        raise RuntimeError("Imported robot has no articulation root")
    if len(body_joints) != 6:
        raise RuntimeError(f"Expected six mobile joints, found {sorted(body_joints)}")
    for name, prim in body_joints.items():
        drive = UsdPhysics.DriveAPI.Apply(prim, "angular")
        drive.CreateTypeAttr("force")
        drive.CreateStiffnessAttr(0.0)
        drive.CreateDampingAttr(12.0 if name in ("left_wheel_joint", "right_wheel_joint") else 0.0)
        drive.CreateMaxForceAttr(2.0 if name in ("left_wheel_joint", "right_wheel_joint") else 0.0)
        drive.CreateTargetVelocityAttr(0.0)
    stage.GetRootLayer().Save()
    print(f"SCENE_OK path={output} articulation={articulation_roots} joints={sorted(body_joints)} collisions={collision_count}")


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
