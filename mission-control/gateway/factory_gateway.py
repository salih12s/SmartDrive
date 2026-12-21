"""One isolated factory per gateway session. A terminal fault requires a new session."""

import csv
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from uuid import uuid4

from ament_index_python.packages import get_package_prefix
from mission_gateway import ApiClient
from delivery_gateway import stop

LIB = Path(get_package_prefix('smartdrive_manipulation')) / 'lib/smartdrive_manipulation'
sys.path.insert(0, str(LIB))
from shift_control import DOCKS, write  # noqa: E402


def sample(out):
    path = out / 'status.json'
    if not path.exists():
        return None
    status = json.loads(path.read_text(encoding='utf-8'))
    trace = out / 'trace.csv'
    if trace.exists():
        # Bound telemetry reads even after many hours.
        with trace.open('rb') as f:
            header = f.readline().decode()
            f.seek(max(f.tell(), trace.stat().st_size - 4096))
            lines = f.read().decode().split('\n')
        if len(lines) < 3:
            return None
        row = next(csv.DictReader([header, lines[-2]]))
        get = lambda k: float(row[k])
        reach = 0.36 * math.cos(get('shoulder_pitch')) + 0.32 * math.cos(
            get('shoulder_pitch') + get('elbow_pitch')
        )
        status.update(
            x=get('base_x'),
            y=get('base_y'),
            yaw=get('yaw'),
            speed=get('speed'),
            omega=get('yaw_rate'),
            arm_x=reach * math.cos(get('shoulder_pan')),
            arm_y=reach * math.sin(get('shoulder_pan')),
            part_x=get('part_x'),
            part_y=get('part_y'),
            part_z=get('part_z'),
            fork_x=-0.82,
            fork_y=-3.15 + get('cart_travel'),
            walk_x=1.02,
            walk_y=-3.15 + get('pedestrian_travel'),
            sim_s=get('time'),
        )
        if row['phase'] not in ('brake', 'drive'):
            status['phase'] = row['phase']
    if 'x' not in status:
        return None
    return dict(
        x=status['x'],
        y=status['y'],
        yaw=status['yaw'],
        linearSpeedMps=status.get('speed', 0.0),
        angularSpeedRadps=status.get('omega', 0.0),
        diagnostics={k: str(v) for k, v in status.items()},
        observedAt=datetime.now(timezone.utc).isoformat(),
    )


class FactoryGateway:
    def __init__(self):
        self.api, self.session = ApiClient(), str(uuid4())
        self.backend = os.environ['MISSION_BACKEND']
        if self.backend not in ('gazebo-v3', 'isaac-v3'):
            raise ValueError('Invalid backend')
        self.out = Path('build/v3') / self.session
        self.out.mkdir(parents=True)
        self.active = None
        self.loaded_mission = None
        self.worker = None

    def post(self, method, **data):
        return self.api.post('/api/gateway/' + method, dict(sessionId=self.session, **data))

    def dispatch(self, cmd):
        if cmd['kind'] == 'cancel':
            if self.loaded_mission == cmd['missionId'] or (
                self.active and self.active['missionId'] == cmd['missionId']
            ):
                raise SystemExit('Cancelled. Factory stopped.')
            return
        station = next((name for name, xy in DOCKS.items() if xy == (cmd['x'], cmd['y'])), None)
        if self.active or cmd['kind'] != 'navigate' or station not in ('A', 'B', 'C') or cmd['yaw']:
            raise RuntimeError('Invalid factory command')
        if self.loaded_mission is not None:
            if cmd['phase'] != 'dropoff' or cmd['missionId'] != self.loaded_mission:
                raise RuntimeError('Expected delivery of the loaded workpiece')
        elif cmd['phase'] != 'pickup':
            raise RuntimeError('Expected a pickup before delivery')
        self.active, self.deadline = cmd, time.monotonic() + 420
        write(
            self.out / 'command.json',
            dict(id=cmd['id'], missionId=cmd['missionId'], station=station, phase=cmd['phase']),
        )

    def run(self):
        args = [sys.executable, LIB / 'pick_place', '--factory', '--dispatch', '--output', self.out]
        if self.backend == 'isaac-v3':
            args = ['bash', 'tools/v3/isaac.sh', str(self.out), '--serve']
        print(f'Factory {self.backend} logs: {self.out}', flush=True)
        with (self.out / 'worker.log').open('w') as log:
            self.worker = subprocess.Popen(
                args,
                stdin=subprocess.PIPE,
                start_new_session=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                env={k: v for k, v in os.environ.items() if not k.startswith('MISSION_')},
            )
        try:
            start = time.monotonic()
            while not (self.out / 'status.json').exists():
                if self.worker.poll() is not None or time.monotonic() - start > 600:
                    raise RuntimeError('Worker startup failed')
                time.sleep(0.25)
            self.post('register', backend=self.backend)
            print('Factory online', flush=True)
            while True:
                self.post('heartbeat')
                cmd = self.post('claim')
                if cmd:
                    self.dispatch(cmd)
                result = self.out / 'result.json'
                data = json.loads(result.read_text()) if result.exists() else None
                frame = sample(self.out)
                if frame:
                    self.post('telemetry', **frame)
                if data:
                    if not self.active or data['commandId'] != self.active['id']:
                        raise RuntimeError('Unmatched worker response')
                    result.unlink()
                    self.post(
                        'result', commandId=self.active['id'], status=data['status'], error=data.get('error')
                    )
                    # The worker holds the cube between pickup and the next claim.
                    self.loaded_mission = self.active['missionId'] if data['status'] == 'LOADED' else None
                    self.active = None
                    if data['status'] == 'FAILED':
                        return
                if self.worker.poll() is not None or (self.active and time.monotonic() > self.deadline):
                    if self.active:
                        self.post(
                            'result',
                            commandId=self.active['id'],
                            status='FAILED',
                            error='Factory worker stopped',
                        )
                    raise RuntimeError('Worker unavailable')
                time.sleep(0.22)
        finally:
            (self.out / 'shutdown').touch()
            if self.backend == 'isaac-v3':
                try:
                    self.worker.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
            stop(self.worker)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    FactoryGateway().run()
