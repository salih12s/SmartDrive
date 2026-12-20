"""Mission Control adapter for one isolated two-station Gazebo world per job."""
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from uuid import UUID, uuid4

from ament_index_python.packages import get_package_prefix
from mission_gateway import ApiClient


def stop(process):
    # Gazebo and the two Nav2 servers share only the worker's process group.
    if process is None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()
    process.stdin.close()


def telemetry(out):
    trace = out / 'trace.csv'
    if not trace.exists():
        return None
    with trace.open() as stream:
        rows = csv.DictReader(stream)
        row = next((r for r in reversed(list(rows)) if r.get('stowed') in ('0', '1')), None)
    if not row:
        return None
    # Actual Gazebo telemetry is display-only. The onboard camera gates arm motion.
    fields = ('phase', 'shoulder_pan', 'shoulder_pitch', 'elbow_pitch', 'left_finger',
              'right_finger', 'part_x', 'part_y', 'part_z', 'time')
    return dict(x=float(row['base_x']), y=float(row['base_y']), yaw=float(row['yaw']),
                linearSpeedMps=float(row['speed']), angularSpeedRadps=float(row['yaw_rate']),
                diagnostics={key: row[key] for key in fields},
                observedAt=datetime.now(timezone.utc).isoformat())


class DeliveryGateway:
    def __init__(self):
        self.api = ApiClient()
        self.session = str(uuid4())
        package = 'smartdrive_manipulation'
        self.binary = Path(get_package_prefix(package)) / 'lib' / package / 'pick_place'
        if os.environ.get('MISSION_BACKEND') != 'gazebo-v2' or not self.binary.is_file():
            raise RuntimeError('Expected the gazebo-v2 profile and V2 build')
        self.process = self.active = None

    def post(self, name, **data):
        return self.api.post('/api/gateway/' + name, dict(sessionId=self.session, **data))

    def finish(self, status, reason=None):
        stop(self.process)
        self.process = None
        command, self.active = self.active, None
        self.post('result', commandId=command['id'], status=status, error=reason)

    def handle(self, command):
        if command['kind'] == 'cancel':
            if self.active and self.active['missionId'] == command['missionId']:
                stop(self.process)
                self.process = self.active = None
            return
        pickup = command['phase'] == 'pickup'
        if (command['kind'] != 'navigate' or command['phase'] not in ('pickup', 'dropoff')
                or (command['x'], command['y'], command['yaw']) != (0 if pickup else 1.6, 0, 0)):
            raise RuntimeError('Unknown V2 station command')
        if pickup:
            if self.process:
                raise RuntimeError('Duplicate active world')
            self.out = Path('build/v2/missions') / str(UUID(command['missionId']))
            self.out.mkdir(parents=True, exist_ok=False)
            self.deadline = time.monotonic() + 210
            self.loaded = False
            with (self.out / 'worker.log').open('w') as log:
                self.process = subprocess.Popen(
                    [sys.executable, self.binary, '--delivery', '--dispatch', '--output', self.out],
                    start_new_session=True, stdin=subprocess.PIPE, text=True,
                    stdout=log, stderr=subprocess.STDOUT,
                    env={k: v for k, v in os.environ.items() if not k.startswith('MISSION_')})
        else:
            if not self.active or not self.loaded or self.active['missionId'] != command['missionId']:
                raise RuntimeError('No verified pickup for this delivery')
            self.process.stdin.write('DELIVER\n')
            self.process.stdin.flush()
        self.active = command

    def poll(self):
        command = self.post('claim')
        if command:
            self.handle(command)
        if not self.process:
            return
        if time.monotonic() > self.deadline:
            self.finish('FAILED', 'V2 simulation timeout')
            return
        sample = telemetry(self.out)
        if sample:
            self.post('telemetry', **sample)
        if self.process.poll() is not None:
            result = self.out / 'result.json'
            data = json.loads(result.read_text()) if result.exists() else {}
            if (self.process.returncode == 0 and self.active['phase'] == 'dropoff'
                    and data.get('passed') and self.loaded):
                self.finish('DELIVERED')
            else:
                self.finish('FAILED', data.get('reason', 'See worker.log'))
        elif not self.loaded and (self.out / 'loaded.json').exists():
            self.post('result', commandId=self.active['id'], status='LOADED')
            self.loaded = True

    def run(self):
        self.post('register', backend='gazebo-v2')
        print('V2 gateway online. Enable dispatch in Mission Control.', flush=True)
        try:
            while True:
                self.post('heartbeat')
                self.poll()
                time.sleep(.3)
        finally:
            stop(self.process)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        DeliveryGateway().run()
    except KeyboardInterrupt:
        pass
