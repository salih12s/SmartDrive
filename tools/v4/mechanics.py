"""Build and exercise three independently driven RevF1 mobile manipulators in Isaac Sim."""

import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

STOW = [math.pi / 2, -2.05, 2.50, 0, math.pi / 2 - 0.45, math.pi / 2, 0.042, 0.042]
TEST = [1.22, -1.80, 2.25, 0.21, 1.22, 1.30, 0.020, 0.020]


def values(text):
    return tuple(map(float, text.split()))


def mount(stage, root, urdf):
    from pxr import Gf, UsdGeom as G, UsdPhysics as P

    links = {link.get('name'): link for link in urdf.findall('link')}
    identity = Gf.Quatd(1.0)
    transforms = {'base_link': (Gf.Vec3d(0.0), identity, root + '/Geometry/base_link')}
    drives = []
    for node in urdf.findall('joint'):
        name = node.get('name')
        parent, child = [node.find(key).get('link') for key in ('parent', 'child')]
        if name != 'mast_mount' and (parent == 'base_link' or parent not in transforms):
            continue
        xyz = Gf.Vec3d(*values(node.find('origin').get('xyz')))
        p, q, base = transforms[parent]
        if child == 'tool0':
            G.Xform.Define(stage, base + '/tool0').AddTranslateOp().Set(xyz)
            continue
        pos, rot = p + q.Transform(xyz), q
        path = root + '/Arm/' + child
        kind = node.get('type')
        jt = {'fixed': P.FixedJoint, 'revolute': P.RevoluteJoint, 'prismatic': P.PrismaticJoint}[kind]
        joint = jt.Define(stage, root + '/Physics/' + name)
        joint.CreateBody0Rel().SetTargets([base])
        joint.CreateBody1Rel().SetTargets([path])
        joint.CreateLocalPos0Attr(Gf.Vec3f(xyz))
        if kind != 'fixed':
            axis = values(node.find('axis').get('xyz'))
            index = next(i for i, v in enumerate(axis) if v)
            joint.CreateAxisAttr('XYZ'[index])
            signed = axis[index]
            angular = kind == 'revolute'
            scale = signed * (180 / math.pi if angular else 1)
            limit = node.find('limit')
            low, high = sorted(float(limit.get(k)) * scale for k in ('lower', 'upper'))
            joint.CreateLowerLimitAttr(low)
            joint.CreateUpperLimitAttr(high)
            a = STOW[len(drives)]
            if angular:
                rot = q * Gf.Rotation(Gf.Vec3d(*axis), math.degrees(a)).GetQuat()
            else:
                pos += q.Transform(Gf.Vec3d(*axis) * a)
            from pxr import PhysxSchema

            state = PhysxSchema.JointStateAPI.Apply(joint.GetPrim(), 'angular' if angular else 'linear')
            state.CreatePositionAttr(a * scale)
            drive = P.DriveAPI.Apply(joint.GetPrim(), 'angular' if angular else 'linear')
            drive.CreateMaxForceAttr(float(limit.get('effort')))
            drive.CreateStiffnessAttr(2000 if angular else 5000)
            drive.CreateDampingAttr(80 if angular else 40)
            drives.append((drive.CreateTargetPositionAttr(a * scale), scale))
        transforms[child] = pos, rot, path
        body = G.Xform.Define(stage, path)
        body.AddTranslateOp().Set(pos)
        body.AddOrientOp().Set(Gf.Quatf(rot))
        P.RigidBodyAPI.Apply(body.GetPrim())
        mass = P.MassAPI.Apply(body.GetPrim())
        link = links[child]
        mass.CreateMassAttr(float(link.find('inertial/mass').get('value')))
        mass.CreateCenterOfMassAttr(values(link.find('inertial/origin').get('xyz')))
        mass.CreateDiagonalInertiaAttr(
            tuple(float(link.find('inertial/inertia').get(k)) for k in ('ixx', 'iyy', 'izz'))
        )
        for i, item in enumerate(link.findall('visual') + link.findall('collision')):
            dest = path + '/shape' + str(i)
            geom = item.find('geometry')[0]
            if geom.tag == 'box':
                shape = G.Cube.Define(stage, dest)
                shape.CreateSizeAttr(1.0)
            else:
                shape = G.Cylinder.Define(stage, dest)
                shape.CreateRadiusAttr(float(geom.get('radius')))
                shape.CreateHeightAttr(float(geom.get('length')))
            origin = item.find('origin')
            shape.AddTranslateOp().Set(Gf.Vec3d(*values(origin.get('xyz', '0 0 0'))))
            if origin.get('rpy'):
                shape.AddRotateXYZOp().Set(tuple(math.degrees(t) for t in values(origin.get('rpy'))))
            if geom.tag == 'box':
                shape.AddScaleOp().Set(Gf.Vec3f(*values(geom.get('size'))))
            if item.tag == 'collision':
                P.CollisionAPI.Apply(shape.GetPrim())
                shape.MakeInvisible()
            else:
                color = {
                    'ivory': (0.82, 0.86, 0.86),
                    'petrol_green': (0.02, 0.54, 0.46),
                    'machined_metal': (0.46, 0.55, 0.60),
                }.get(item.find('material').get('name'), (0.08, 0.12, 0.16))
                shape.CreateDisplayColorAttr([color])
    if len(drives) != 8:
        raise RuntimeError('Expected six rotary joints and two fingers')
    return drives


def assemble(app, local):
    import omni.usd, omni.physx
    from pxr import UsdGeom as G, UsdPhysics as P, Gf

    omni.usd.get_context().new_stage()
    app.update()
    stage = omni.usd.get_context().get_stage()
    G.SetStageMetersPerUnit(stage, 1.0)
    G.SetStageUpAxis(stage, G.Tokens.z)
    scene = P.Scene.Define(stage, '/World/Scene')
    scene.CreateGravityDirectionAttr((0, 0, -1))
    scene.CreateGravityMagnitudeAttr(9.81)
    floor = G.Cube.Define(stage, '/World/Floor')
    floor.CreateSizeAttr(1.0)
    floor.AddTranslateOp().Set(Gf.Vec3d(0, 0, -0.05))
    floor.AddScaleOp().Set(Gf.Vec3f(9, 7, 0.1))
    P.CollisionAPI.Apply(floor.GetPrim())
    from pxr import UsdShade

    materials = {}
    for name in ('WheelRubber', 'CasterRubber', 'GroundGrip'):
        material = UsdShade.Material.Define(stage, '/World/Materials/' + name)
        material.GetPrim().GetReferences().AddReference(
            str(local / 'factory.usda'), '/World/Materials/' + name
        )
        materials[name] = material

    def bind(prim, name):
        UsdShade.MaterialBindingAPI.Apply(prim).Bind(materials[name], materialPurpose='physics')

    bind(floor.GetPrim(), 'GroundGrip')
    robots = []
    urdf = ET.parse(local / 'mobile.urdf')
    for i in range(3):
        root = f'/World/AMR{i + 1}'
        robot = G.Xform.Define(stage, root)
        robot.GetPrim().GetReferences().AddReference(str(local / 'factory.usda'), '/World/Robot')
        robot.GetPrim().GetAttribute('xformOp:translate').Set(Gf.Vec3d(-1.0, i * 2.0 - 2.0, 0.08))
        for part in (
            'left_wheel_link',
            'right_wheel_link',
            'front_caster_link/front_support_wheel_link',
            'rear_caster_link/rear_support_wheel_link',
        ):
            bind(
                stage.GetPrimAtPath(root + '/Geometry/base_link/' + part + '/cylinder'),
                'CasterRubber' if 'caster' in part else 'WheelRubber',
            )
        drives = mount(stage, root, urdf)
        wheels = [
            stage.GetPrimAtPath(root + '/Physics/' + side + '_wheel_joint').GetAttribute(
                'drive:angular:physics:targetVelocity'
            )
            for side in ('left', 'right')
        ]
        robots.append((root, drives, wheels))
    return stage, robots


def run(app, local, out):
    import omni.physx
    from pxr import UsdGeom as G

    stage, robots = assemble(app, local)
    velocities = (0.18, 0.12, 0.07)
    app.update()
    stage.Flatten().Export(str(out / 'revf1-fleet.usdc'))
    physics = omni.physx.get_physx_interface()
    physics.start_simulation()
    dt = 1 / 240
    samples = []
    for step in range(1200):
        for i, (_, drives, wheels) in enumerate(robots):
            for wheel in wheels:
                wheel.Set(
                    math.degrees(velocities[i] / 0.08)
                    * max(0.0, min(1.0, (step - 180) / 60, (660 - step) / 60))
                )
            u = max(0, min(1, (step - 710) / 240))
            for (target, scale), a, b in zip(drives, STOW, TEST):
                target.Set((a + (b - a) * u) * scale)
        physics.update_simulation(dt, step * dt)
        physics.update_transformations(False, True, False)
        if step in (179, 700, 1199):
            snap = []
            cache = G.XformCache()
            for root, _, _ in robots:

                def frame(key):
                    path = '/Geometry/base_link' if key == 'base' else '/Arm/' + key
                    return cache.GetLocalToWorldTransform(stage.GetPrimAtPath(root + path))

                def pos(key):
                    return frame(key).ExtractTranslation()

                base = pos('base')
                tool = pos('gripper_link/tool0')
                gap = (pos('left_pad') - pos('right_pad')).GetLength() - 0.012
                angles = []
                for parent, child, axis in [
                    ('base', 'turret_link', 2),
                    ('turret_link', 'upper_arm_link', 1),
                    ('upper_arm_link', 'elbow_link', 1),
                    ('elbow_link', 'forearm_link', 0),
                    ('forearm_link', 'wrist_link', 1),
                    ('wrist_link', 'gripper_link', 0),
                ]:
                    relative = frame(child) * frame(parent).GetInverse()
                    q = relative.ExtractRotationQuat()
                    angles.append(
                        math.remainder(2 * math.atan2(q.GetImaginary()[axis], q.GetReal()), 2 * math.pi)
                    )
                snap.append(dict(base=list(base), tool=list(tool - base), gap_m=gap, angles=angles))
            samples.append(snap)

    checks = []
    for a, b, c in zip(*samples):
        dx = b['base'][0] - a['base'][0]
        errors = [abs(x - y) for x, y in zip(c['angles'], TEST)]
        checks.append(
            dict(
                travel_m=dx,
                command_mps=velocities[len(checks)],
                lateral_m=abs(b['base'][1] - a['base'][1]),
                joint_error_rad=errors,
                arm_m=math.dist(b['tool'], c['tool']),
                opened_m=a['gap_m'],
                closed_m=c['gap_m'],
                base_z_m=c['base'][2],
            )
        )
    passed = all(
        0.07 < x['travel_m'] < 0.45
        and x['lateral_m'] < 0.045
        and max(x['joint_error_rad']) < 0.04
        and x['arm_m'] > 0.03
        and 0.078 < x['opened_m'] < 0.09
        and 0.035 < x['closed_m'] < 0.045
        and 0.07 < x['base_z_m'] < 0.09
        for x in checks
    )
    passed = passed and all(a['travel_m'] > b['travel_m'] + 0.015 for a, b in zip(checks, checks[1:]))
    report = dict(engine='Isaac Sim PhysX', steps=1200, hz=240, robots=checks, passed=passed)
    (out / 'mechanics.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report,flush=True)
    if not passed:
        raise RuntimeError('Mechanical acceptance failed')
    import runpy

    runpy.run_path(str(local / 'twin.py'))['export'](out)


if __name__ == '__main__':
    import sys
    from isaacsim import SimulationApp

    directory = Path(sys.argv[1])
    app = SimulationApp({'headless': True, 'multi_gpu': False, 'limit_cpu_threads': 6})
    try:
        run(app, directory, directory)
    finally:
        app.close()
