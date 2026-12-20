"""Headless Isaac Sim / PhysX transfer cell. No hardware or ROS drive outputs."""

import argparse
import math
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shift_control import DOCKS, Shift, write
from traffic import FIXED, SUPPORTS, actors, clearance, route


class IsaacShift(Shift):
    # Kinematic drive and Cartesian tool. The workpiece is a dynamic PhysX
    # rigid body, constrained only while the simulated vacuum tool is engaged.
    dt = 1 / 20

    def __init__(self, app, out, endurance):
        import omni.physx
        import omni.usd
        from pxr import Gf, UsdGeom, UsdPhysics

        super().__init__(out)
        self.endurance = endurance
        self.g = Gf
        self.stage = stage = omni.usd.get_context().get_stage()
        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
        scene = UsdPhysics.Scene.Define(stage, '/World/PhysicsScene')
        scene.CreateGravityDirectionAttr((0, 0, -1))
        scene.CreateGravityMagnitudeAttr(9.81)

        def box(name, p, dims, color, moving=False, collision=True):
            shape = UsdGeom.Cube.Define(stage, '/World/' + name)
            shape.CreateSizeAttr(1.0)
            shape.CreateDisplayColorAttr([color])
            pos = shape.AddTranslateOp()
            pos.Set(Gf.Vec3d(*p))
            rot = shape.AddRotateZOp()
            rot.Set(0.0)  # PhysX restores the authored transform when the stage resets.
            shape.AddScaleOp().Set(Gf.Vec3f(*dims))
            if collision:
                UsdPhysics.CollisionAPI.Apply(shape.GetPrim())
            if moving:
                body = UsdPhysics.RigidBodyAPI.Apply(shape.GetPrim())
                body.CreateKinematicEnabledAttr(True)
            return pos, rot

        box('Floor', (0, 0, -0.05), (9, 7, 0.1), (0.35, 0.36, 0.38))
        for i, (x, y, w, h) in enumerate(FIXED):
            z = 0.675 if i < 2 else 0.325
            box('Obstacle' + str(i), (x, y, z), (w, h, 2 * z), (0.18, 0.32, 0.55))
        for name, (x, y) in DOCKS.items():
            if name == 'D':
                box('Charger', (x, y, 0.002), (0.7, 0.65, 0.004), (0.1, 0.65, 0.4))
                continue
            box('Bench' + name, (x, y + 0.55, 0.66), (0.76, 0.36, 0.04), (0.4, 0.51, 0.6))
            box('Support' + name, (x, y + 0.63, 0.32), (0.4, 0.18, 0.64), (0.24, 0.3, 0.4))
        self.xy = DOCKS['D']
        self.yaw = 0.0
        self.base, self.rotation = box(
            'Base', (*self.xy, 0.20), (0.652, 0.556, 0.32), (0.07, 0.28, 0.3), True
        )
        self.tool, _ = box('Tool', (*self.xy, 0.99), (0.05, 0.05, 0.04), (0.5, 0.65, 0.65), True, False)
        self.hand = (0.0, 0.0, 0.99)
        self.traffic = []
        for name, (x, y, w, h), z, color in zip(
            ('Pedestrian', 'Forklift'), actors(0), (0.85, 0.56), ((0.9, 0.26, 0.4), (0.98, 0.65, 0.04))
        ):
            self.traffic.append((box(name, (x, y, z), (w, h, 2 * z), color, True)[0], z))
        self.part, _ = box('Cargo', self.target('A'), (0.048,) * 3, (1.0, 0.42, 0.03))
        block = stage.GetPrimAtPath('/World/Cargo')
        UsdPhysics.RigidBodyAPI.Apply(block)
        UsdPhysics.MassAPI.Apply(block).CreateMassAttr(0.08)
        joint = UsdPhysics.FixedJoint.Define(stage, '/World/Vacuum')
        joint.CreateBody0Rel().SetTargets(['/World/Tool'])
        joint.CreateBody1Rel().SetTargets(['/World/Cargo'])
        joint.CreateLocalPos0Attr((0.0, 0.0, -0.044 / 0.04))  # tool-local units, scaled 40 mm
        self.vacuum = joint.CreateJointEnabledAttr(False)
        self.engaged = False
        self.elapsed = self.steps = self.faults = 0
        self.last_frame = None
        self.dropout_until = -1.0
        self.previous_pose = None
        self.closest = math.inf
        self.last_wall = time.monotonic()
        app.update()
        self.physics = omni.physx.get_physx_interface()
        self.physics.start_simulation()
        self.stage.GetRootLayer().Export(str(out / 'cell.usda'))
        self.hold(0.6)
        self.status('Hazır')

    @staticmethod
    def target(station):
        x, y = DOCKS[station]
        return x + 0.16, y + 0.54, 0.704

    def status(self, phase, speed=0.0, omega=0.0):
        walk, fork = actors(self.elapsed)
        x, y, z = self.part.Get()
        super().status(
            phase=phase,
            x=self.xy[0],
            y=self.xy[1],
            yaw=self.yaw,
            sim_s=self.elapsed,
            speed=speed,
            omega=omega,
            arm_x=self.hand[0],
            arm_y=self.hand[1],
            part_x=x,
            part_y=y,
            part_z=z,
            fork_x=fork[0],
            fork_y=fork[1],
            walk_x=walk[0],
            walk_y=walk[1],
        )

    def step(self, phase, velocity=0.0, omega=0.0, arm=False):
        t = self.steps * self.dt
        active = actors(t)
        for (op, z), (u, v, _, _) in zip(self.traffic, active):
            if t < 27:
                op.Set(self.g.Vec3d(u, v, z))
        gap = min(clearance(self.xy, b) for b in FIXED + SUPPORTS + active)
        self.closest = min(self.closest, gap)
        # Circumscribed chassis radius is 0.429 m, including every yaw.
        if gap < 0.43:
            raise RuntimeError(f'clearance lost at {self.xy}, t={t:.2f}')
        x, y = self.xy
        a, b, h = self.hand
        pose = (self.xy, self.yaw, self.hand)
        if not self.previous_pose or self.previous_pose[0] != self.xy:
            self.base.Set(self.g.Vec3d(x, y, 0.20))
        if not self.previous_pose or self.previous_pose[1] != self.yaw:
            self.rotation.Set(math.degrees(self.yaw))
        if not self.previous_pose or self.previous_pose[::2] != pose[::2]:
            self.tool.Set(self.g.Vec3d(x + a, y + b, h))
        self.previous_pose = pose
        self.physics.update_simulation(self.dt, t)
        self.physics.update_transformations(False, True, False)
        self.steps += 1
        self.elapsed = self.steps * self.dt
        self.battery.consume(self.dt, velocity, omega, arm)
        if self.engaged:
            actual = self.part.Get()
            slip = math.dist(actual, (x + a, y + b, h - 0.044))
            if not slip < 0.034:
                raise RuntimeError(f'payload lost at {actual}, tool={self.tool.Get()}, slip={slip}')
            if velocity or omega:
                self.lowest = min(self.lowest, actual[2])
                if actual[2] < 0.804:
                    raise RuntimeError('insufficient carrying height')
        if time.monotonic() - self.last_wall > 0.3:
            if (self.out / 'shutdown').exists():
                raise RuntimeError('session stopped')
            self.status(phase, velocity, omega)
            self.last_wall = time.monotonic()

    def hold(self, seconds):
        for _ in range(math.ceil(seconds / self.dt)):
            self.step('Bekliyor')

    def turn(self, angle):
        delta = math.remainder(angle - self.yaw, math.tau)
        n = math.ceil(abs(delta) / (0.75 * self.dt))
        for _ in range(n):
            self.yaw += delta / n
            self.step('Dönüş', omega=delta / n / self.dt)
        self.yaw = angle

    def drive(self, path):
        for goal in path:
            x, y = self.xy
            dx, dy = goal[0] - x, goal[1] - y
            length = math.hypot(dx, dy)
            if length < 1e-6:
                continue
            self.read_traffic()
            self.turn(math.atan2(dy, dx))
            n = math.ceil(length / (0.36 * self.dt))
            for i in range(1, n + 1):
                point = (x + dx * i / n, y + dy * i / n)
                predictions = self.read_traffic()
                if any(clearance(point, b) < 0.46 for b in predictions):
                    return False
                self.xy = point
                self.step('Sürüş', velocity=length / n / self.dt)
                if self.engaged:
                    self.distance += length / n
        return True

    def travel(self, name):
        if self.station == name:
            return
        goal = DOCKS[name]
        if self.endurance and self.active and self.jobs in (9, 39, 79):
            # Suppress sensor updates at three known departures during the soak.
            self.last_frame = None
            self.dropout_until = self.elapsed + 0.65
            self.faults += 1
        if self.station == 'A' and name == 'B':
            approach = (1.78, -1.32)
            path = route(self.xy, approach) + route(approach, goal)
        else:
            path = route(self.xy, goal)
        for attempt in range(5):
            if self.drive(path):
                break
            self.record('blocked', location=self.xy, at=self.elapsed)
            self.hold(2.0)
            self.replans += 1
            new_path = route(self.xy, goal, actors(self.elapsed))
            self.record('replan', previous=path, path=new_path)
            path = new_path
        else:
            raise RuntimeError('persistent blockage')
        self.turn(0.0)
        self.hold(0.5)
        if math.dist(tuple(self.base.Get())[:2], goal) > 0.004:
            raise RuntimeError('outside dock')
        self.station = name
        self.record('dock', station=name, at=self.elapsed)

    def read_traffic(self):
        """Predictive occupancy from the scripted traffic feed, with a freshness gate."""
        for attempt in range(5):
            if self.elapsed >= self.dropout_until:
                forecast = tuple(b for j in range(6) for b in actors(self.elapsed + j * 0.16))
                self.last_frame = (self.elapsed, forecast)
            if self.last_frame and 0 <= self.elapsed - self.last_frame[0] <= 0.25:
                if attempt:
                    self.recoveries += 1
                    self.record('sensor_recovered', attempt=attempt + 1, at=self.elapsed)
                return self.last_frame[1]
            self.record('stale_sample', at=self.elapsed, location=self.xy)
            self.hold(0.4)
        raise RuntimeError('sensor timeout')

    def move(self, end):
        start = self.hand
        n = max(1, math.ceil(math.dist(start, end) / (0.18 * self.dt)))
        for i in range(1, n + 1):
            u = i / n
            q = u * u * (3 - 2 * u)
            self.hand = tuple(a + (b - a) * q for a, b in zip(start, end))
            self.step('Kol hareketi', arm=True)

    def transfer(self, name, pickup):
        target = self.target(name)
        if pickup:
            if not math.dist(self.part.Get(), target) < 0.01:
                raise RuntimeError('missing workpiece')
            self.distance, self.lowest = 0.0, math.inf
        self.move((0.16, 0.54, 0.99))
        self.move((0.16, 0.54, 0.748 if pickup else 0.750))
        self.hold(0.2)
        self.vacuum.Set(pickup)
        self.engaged = pickup
        self.hold(0.2)
        self.move((0.16, 0.54, 0.99))
        self.move((0.0, 0.0, 0.99))
        if pickup:
            if self.part.Get()[2] < 0.804:
                raise RuntimeError('lift failed')
            return dict(lift_mm=1000 * (self.part.Get()[2] - 0.704))
        errors = []
        for _ in range(math.ceil(0.5 / self.dt)):
            self.step('Teslimat kontrolü')
            errors.append(math.dist(self.part.Get(), target))
        if not max(errors) <= 0.01 or self.distance < 2.9 or not math.isfinite(self.lowest):
            raise RuntimeError(f'unverified placement {self.part.Get()}')
        return dict(error_mm=max(errors) * 1000, travel_m=self.distance, lift_mm=(self.lowest - 0.704) * 1000)


def run(app, out, count):
    for artifact in ('events.jsonl', 'summary.json'):
        if (out / artifact).exists():
            raise RuntimeError('Use a new session directory')
    shift = IsaacShift(app, out, count > 0)
    if count == 0:
        shift.serve()
        return
    for i in range(count):
        for phase, station in [('pickup', 'ABC'[i % 3]), ('dropoff', 'BCA'[i % 3])]:
            shift.command(dict(id=f'{i}-{phase}', missionId=str(i + 1), phase=phase, station=station))
        if i % 10 == 0:
            print('Completed', shift.jobs, flush=True)
    shift.travel('D')
    shift.recharge()
    shift.status('Park')
    report = dict(
        engine='Isaac Sim PhysX',
        completed=shift.jobs,
        steps=shift.steps,
        physics_s=shift.elapsed,
        clock_s=shift.elapsed + shift.charge_time,
        min_clearance_m=shift.closest - 0.43,
        charges=shift.battery.cycles,
        replans=shift.replans,
        recoveries=shift.recoveries,
        station=shift.station,
        passed=shift.jobs == count and shift.station == 'D' and shift.recoveries == shift.faults,
    )
    write(out / 'summary.json', report)
    print(report, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--serve', action='store_true')
    mode.add_argument('--jobs', type=int, choices=range(1, 101), metavar='1..100')
    args = parser.parse_args()
    from isaacsim import SimulationApp

    app = SimulationApp({'headless': True, 'multi_gpu': False, 'limit_cpu_threads': 6})
    try:
        run(app, args.out, args.jobs or 0)
    finally:
        app.close()
