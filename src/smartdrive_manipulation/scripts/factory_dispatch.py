"""A long-lived Nav2 + Gazebo session, including independent bench verification."""

import math
import os
from contextlib import ExitStack
from pathlib import Path
import subprocess
from time import monotonic

from ament_index_python.packages import get_package_prefix
import delivery
from factory_nav import FactoryNav
from factory_ops import STATIONS, audit_load, handle, layout, visual_stop
from shift_control import Shift


class GazeboShift(Shift):
    def __init__(self, out, nav, arm, names, cameras, calibration, reject):
        super().__init__(out)
        self.nav, self.arm, self.names = nav, arm, names
        self.cameras, self.calibration, self.reject = cameras, calibration, reject
        self.station = None  # D still requires a fresh optical check.
        self.last_publish = 0.0
        self.frame = None
        self.cursor = (0, 0)
        nav.observe = self.observe

    def observe(self, state, elapsed):
        self.battery.consume(elapsed, state.speed, state.omega, arm=elapsed > 0.04)
        if monotonic() - self.last_publish >= 0.22:
            self.status(phase='Sürüş' if state.left_cmd or state.right_cmd else 'Duruş')
            self.last_publish = monotonic()

    def travel(self, station):
        previous = self.station
        self.stop = dict(station=station, action=f'{self.jobs}-{station}', paths=[])
        if station != previous and not (previous is None and station == 'D'):
            goals = []
            if station == 'B' and previous in ('A', 'D'):
                goals.append((1.78, -1.18, math.pi / 2))
            if previous == 'B' and station in ('A', 'D'):
                goals.append((1.78, -1.18, -math.pi / 2))
            goals.append(STATIONS[station][1:])
            for goal in goals:
                for attempt in range(3):
                    try:
                        self.stop['paths'].append(self.nav.go(*goal))
                        break
                    except RuntimeError as exc:
                        if attempt == 2 or not str(exc).startswith('Nav2 error'):
                            raise
                        self.replans += 1
                        self.record('replan', reason=str(exc), goal=goal)
                        for _ in range(50):
                            self.nav.brake()
                if attempt:
                    self.recoveries += 1
        self.frame = visual_stop(self.nav, self.out, station, self.stop)
        self.station = station
        self.record('dock', **self.stop)

    def transfer(self, station, pickup):
        rows = handle(
            self.nav,
            self.arm,
            self.names,
            self.cameras[station] if pickup else None,
            self.calibration,
            self.stop,
            self.frame,
            self.reject,
            self.cursor,
        )
        if int(rows[-1]['pedestal_contact_ticks']) or int(rows[-1]['barrier_contact_ticks']):
            raise RuntimeError('unexpected contact during transfer')
        if pickup:
            self.pick = self.stop
            return dict(center=self.pick['vision']['center_m'], tick=self.pick['end_tick'], vision=self.pick['vision'])
        if not audit_load(rows, self.pick, self.stop, self.cursor[0]):
            raise RuntimeError('loaded transit audit failed')
        self.cursor = self.stop['end_tick'] // 20, (self.out / 'trace.csv').stat().st_size
        return dict(
            error_mm=self.stop['placement_error_mm'],
            travel_m=self.stop['loaded_travel_m'],
            lift_mm=self.stop['minimum_loaded_lift_mm'],
            tick=self.stop['end_tick'],
        )


def run(args, prepare, write_plan, names, reject):
    out = args.output.resolve()
    os.environ['GZ_PARTITION'] = f'smartdrive_shift_{os.getpid()}'
    arm, _, _, calibration = prepare(out, (0.0, 0.0), True, False, 'obstacle', True, factory=True)
    cameras, obstacles = layout(out, dispatch=True)
    write_plan(out / 'scan.txt', [('brake', delivery.STOW)])
    exe = Path(get_package_prefix('smartdrive_manipulation')) / 'lib/smartdrive_manipulation/bench_physics'
    with subprocess.Popen(
        [exe, out / 'scene.sdf', out / 'scan.txt', out / 'trace.csv', '--mobile'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as physics:
        try:
            with ExitStack() as stack:
                nav = FactoryNav(stack, out, physics, STATIONS['D'][1:], obstacles)
                GazeboShift(out, nav, arm, names, cameras, calibration, reject).serve()
        finally:
            if physics.poll() is None:
                physics.communicate('HOLD\n', timeout=15)
    return 0
