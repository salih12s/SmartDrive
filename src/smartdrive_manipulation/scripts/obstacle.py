"""MoveIt 2 collision checks and OMPL detours for the stationary V2 experiment."""
from itertools import groupby
import json
import math
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_path


MARGIN = .012  # Inflate the barrier by 12 mm on every face in the planner only.


def add_barrier(world, blocked):
    table = world.find("model[@name='station']/link[@name='table']")
    # The obstacle belongs to the station, so its geometry is known a priori.
    center = (.55, .012, .89) if blocked else (.57, .012, .82)
    size = (.42, .04, .42) if blocked else (.16, .04, .28)
    for kind in ('collision', 'visual'):
        obj = ET.SubElement(table, kind, name='barrier')
        ET.SubElement(obj, 'pose').text = ' '.join(map(str, center)) + ' 0 0 0'
        box = ET.SubElement(ET.SubElement(obj, 'geometry'), 'box')
        ET.SubElement(box, 'size').text = ' '.join(map(str, size))
        if kind == 'visual':
            ET.SubElement(ET.SubElement(obj, 'material'), 'diffuse').text = '0.65 0.04 0.13 1'


def stage(phase):
    if phase in ('lift', 'transfer', 'lower', 'carry', 'loaded', 'extend'):
        return 1  # cube travels with the tool
    return 2 if phase in ('release', 'retract', 'settle', 'fold', 'parked') else 0


def interpolate(route, scene):
    """Quintic rest-to-rest joint moves, ending on a 20 ms trace boundary."""
    for start, end in zip(route, route[1:]):
        angle = max(abs(a-b) for a, b in zip(start, end, strict=True))
        distance = math.dist(scene.tcp(start), scene.tcp(end))
        # Peak normalized speed is 1.875. Keep some headroom for tracking.
        seconds = max(.55, 1.875 * angle / .95, math.sqrt(6 * distance / .9))
        ticks = 20 * math.ceil(seconds * 50)
        for i in range(1, ticks + 1):
            u = i / ticks
            s = u**3 * (10 - 15*u + 6*u*u)
            yield tuple(a + (b-a)*s for a, b in zip(start, end, strict=True))


class ObstaclePlan:
    def __init__(self, out, arm, names, side, source, target, frame=None, suffix=''):
        import v2_planning

        table = ET.parse(out / 'scene.sdf').find("world/model[@name='station']/link[@name='table']")

        def geometry(name):
            shape = table.find(f"collision[@name='{name}{suffix}']")
            pose = list(map(float, shape.findtext('pose').split()))
            if any(pose[3:]):
                raise ValueError('Only axis-aligned station boxes are supported')
            size = list(map(float, shape.findtext('geometry/box/size').split()))
            return frame.box(pose[:3], size) if frame else pose[:3] + size

        config = get_package_share_path('smartdrive_manipulation') / 'config'
        self.scene = v2_planning.BenchScene(
            str(out / 'robot.urdf'), str(config / 'smartdrive_v2.srdf'), names, arm.base_z,
            geometry('tabletop'), geometry('barrier'), MARGIN, side, source, target)
        self.arm, self.names, self.out = arm, names, out
        self.frame = frame
        self.report = {'planner': 'OMPL RRTConnect', 'collision': 'MoveIt 2 / FCL',
                       'margin_mm': MARGIN*1000, 'legs': {}, 'status': 'held'}
        self.lines = {}

    def plan(self, reference, reject):
        def line(samples):
            points = [self.scene.tcp(q) for q in samples[19::20]]
            return [self.frame.world(p) for p in points] if self.frame else points

        result = []
        previous = reference[0][1]
        for phase, samples in groupby(reference, key=lambda row: row[0]):
            original = [q for _, q in samples]
            chosen = original
            mode = stage(phase)
            if phase in ('align', 'transfer'):
                hit = next((reason for q in original if (reason := self.scene.collision(q, mode))), '')
                leg = self.report['legs'][phase] = {'direct_collision': hit}
                if hit:
                    route = self.scene.route(previous, original[-1], mode)
                    if not route:
                        raise reject('no_collision_free_path: ' + phase)
                    chosen = list(interpolate(route, self.scene))
                    leg['waypoints'] = len(route)
                leg['steps'] = len(chosen)
                self.lines[phase] = {
                    'reference': line(original),
                    'planned': line(chosen),
                }
            # Recheck the entire timed plan, including vertical and grasp phases.
            for q in chosen:
                self.arm.check(q, previous)
                contact = self.scene.collision(q, mode)
                if contact:
                    raise reject(f'collision in {phase}: {contact}')
                result.append((phase, q))
                previous = q
        self.report.update(status='planned', checked_samples=len(result))
        (self.out / 'paths.json').write_text(json.dumps(self.lines) + '\n')
        return result

    def audit(self, rows, metrics):
        # Replay the measured arm states through FCL. Gazebo's contact count
        # independently includes the actual loose cube and every physics tick.
        hits = 0
        for row in rows:
            q = tuple(float(row[name]) for name in self.names)
            hits += bool(self.scene.collision(q, stage(row['phase']), measured=True))
        ticks = int(rows[-1]['barrier_contact_ticks'])
        self.report.update(status='executed', measured_samples=len(rows),
                           measured_collisions=hits, barrier_contact_ticks=ticks)
        metrics['checks'].update(clear_measured_path=hits == 0, no_barrier_contact=ticks == 0)
        metrics['passed'] = all(metrics['checks'].values())
