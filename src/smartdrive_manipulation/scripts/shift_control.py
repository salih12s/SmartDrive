"""Single-cargo dispatch protocol shared by Gazebo and Isaac Sim workers."""

import json
import math
from pathlib import Path
import time

DOCKS = {'A': (0.05, -1.65), 'B': (1.78, 2.40), 'C': (-1.25, 1.67), 'D': (-1.85, -1.65)}


def write(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, allow_nan=False), encoding='utf-8')
    for _ in range(50):
        try:
            tmp.replace(path)
            return
        except PermissionError:  # Windows may have a concurrent telemetry reader.
            time.sleep(0.01)
    raise RuntimeError('Cannot publish ' + path.name)


class Battery:
    """Simulation energy budget. Wh, W, s. Reserve covers one trip plus return."""

    capacity = 48.0
    reserve = 12.0

    def __init__(self, percent):
        if not 0 < percent <= 100:
            raise ValueError('invalid initial SOC')
        self.wh = self.capacity * percent / 100
        self.cycles = 0

    def consume(self, seconds, speed=0.0, angular=0.0, arm=False):
        watts = 38 + abs(speed) * 245 + abs(angular) * 24 + 85 * arm
        if seconds < 0 or not math.isfinite(seconds * watts):
            raise RuntimeError('invalid energy sample')
        self.wh -= seconds * watts / 3600.0
        if self.wh <= 0:
            raise RuntimeError('battery depleted')

    def charge(self, station, loaded):
        if station != 'D' or loaded:
            raise RuntimeError('charge interlock')
        duration = (self.capacity - self.wh) * 3600 / 180.0
        self.cycles += 1
        self.wh = self.capacity
        return duration


class Shift:
    def __init__(self, out, percent=20):
        self.out = Path(out)
        self.battery = Battery(percent)
        self.cargo, self.station = 'A', 'D'
        self.active = None
        self.jobs = self.replans = self.recoveries = 0
        self.charge_time = 0.0
        self.events = self.out / 'events.jsonl'
        self.last = {}

    def record(self, event, **values):
        with self.events.open('a', encoding='utf-8') as f:
            print(json.dumps(dict(event=event, jobs=self.jobs, **values), allow_nan=False), file=f)

    def status(self, **fields):
        self.last.update(fields)
        self.last.update(
            cargo='v3-' + self.cargo.lower(),
            jobs=self.jobs,
            recoveries=self.recoveries,
            replans=self.replans,
            soc=round(self.battery.wh * 100 / self.battery.capacity, 2),
            charges=self.battery.cycles,
            charge_s=round(self.charge_time, 2),
        )
        write(self.out / 'status.json', self.last)

    def recharge(self):
        self.status(phase='Şarj')
        seconds = self.battery.charge(self.station, self.active is not None)
        self.charge_time += seconds  # advance the operational clock, not the parked physics
        self.record('charged', station=self.station, duration_s=seconds)
        self.status(phase='Hazır')

    def command(self, request):
        station, mission = request['station'], request['missionId']
        if station not in ('A', 'B', 'C') or not mission:
            raise RuntimeError('unknown station or job')
        pickup = request['phase'] == 'pickup'
        if pickup:
            if self.active or self.cargo != station:
                raise RuntimeError('workpiece unavailable')
            if self.battery.wh < self.battery.reserve:
                if self.station != 'D':
                    self.travel('D')
                self.recharge()
        elif request['phase'] != 'dropoff' or self.active != mission or station == self.cargo:
            raise RuntimeError('unmatched delivery')
        self.travel(station)
        evidence = self.transfer(station, pickup)
        if pickup:
            self.active = mission
        else:
            self.cargo = station
            self.jobs += 1
            self.active = None
        result = dict(
            commandId=request['id'],
            missionId=mission,
            station=station,
            status='LOADED' if pickup else 'DELIVERED',
            **evidence,
        )
        self.record('result', **result)
        self.status(phase='Kavrama doğrulandı' if pickup else 'Teslim edildi')
        return result

    def serve(self):
        self.status(phase='Hazır')
        inbox = self.out / 'command.json'
        while True:
            if (self.out / 'shutdown').exists():
                return
            if not inbox.exists():
                time.sleep(0.04)
                continue
            request = json.loads(inbox.read_text(encoding='utf-8'))
            inbox.unlink()
            try:
                result = self.command(request)
            except Exception as exc:
                self.record('halt', reason=str(exc))
                write(
                    self.out / 'result.json', dict(commandId=request['id'], status='FAILED', error=str(exc))
                )
                raise
            write(self.out / 'result.json', result)
