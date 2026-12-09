"""Real Gazebo mission interrupted by API container outage and reconnect."""
import argparse
import json
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

from api_flow import env_file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    key = env_file(Path('mission-control/.env'))['MISSION_OPERATOR_KEY']
    base = 'http://127.0.0.1:8080'
    report = {'category': 'REAL Gazebo + API outage/reconnect',
              'checks': {}, 'error': None, 'passed': False}
    stopped = False

    def call(path, data=None, idem=None):
        h = {'X-Api-Key': key, 'Content-Type': 'application/json'}
        if idem: h['Idempotency-Key'] = idem
        req = urllib.request.Request(base + path, headers=h,
            data=json.dumps(data).encode() if data is not None else None,
            method='POST' if data is not None else 'GET')
        with urllib.request.urlopen(req, timeout=5) as response: return json.load(response)

    def state(): return call('/api/state')
    try:
        first = state()
        if first['robot']['status'] == 'OFFLINE': raise RuntimeError('Gateway offline')
        if any(m['state'] in ('QUEUED','ASSIGNED','NAVIGATING_TO_PICKUP','WAITING_FOR_LOAD',
                              'NAVIGATING_TO_DROPOFF','WAITING_FOR_UNLOAD') for m in first['missions']):
            raise RuntimeError('Pre-existing mission')
        before_session = first['robot']['gatewaySessionId']
        if not first['robot']['armed']: call('/api/robot/arm', {})
        task = call('/api/missions', {'pickupStationId':'pickup-west',
                    'dropoffStationId':'dropoff-east','priority':50},str(uuid.uuid4()))
        report['mission_id'] = task['id']
        deadline = time.monotonic() + 45
        while True:
            state_now = state()
            if abs(state_now['robot']['linearSpeedMps'] or 0) > 0.10: break
            if time.monotonic() > deadline: raise TimeoutError('robot did not move')
            time.sleep(0.3)
        report['checks']['moving_before_outage'] = True
        report['speed_before_mps'] = state_now['robot']['linearSpeedMps']
        subprocess.run(['docker.exe','stop','mission-control-api-1'],check=True,
                       stdout=subprocess.DEVNULL,timeout=30)
        stopped = True
        time.sleep(8)
        subprocess.run(['docker.exe','start','mission-control-api-1'],check=True,
                       stdout=subprocess.DEVNULL,timeout=30)
        stopped = False
        deadline = time.monotonic() + 30
        while True:
            try: after = state()
            except OSError:
                if time.monotonic() > deadline: raise
                time.sleep(0.5); continue
            break
        persisted = next(m for m in after['missions'] if m['id'] == task['id'])
        report['checks']['mission_failed_after_restart'] = persisted['state'] == 'FAILED'
        report['checks']['robot_disarmed_after_restart'] = after['robot']['armed'] is False
        deadline = time.monotonic() + 20
        while (after['robot']['gatewaySessionId'] == before_session or
               after['robot']['linearSpeedMps'] is None) and time.monotonic() < deadline:
            time.sleep(0.5); after = state()
        report['checks']['new_session_requires_rearm'] = (after['robot']['gatewaySessionId'] != before_session and
                                                          after['robot']['armed'] is False)
        quiet = 0
        while time.monotonic() < deadline:
            after = state()
            quiet = quiet + 1 if abs(after['robot']['linearSpeedMps'] or 0) < 0.025 else 0
            if quiet >= 3: break
            time.sleep(0.5)
        report['checks']['measured_stop_after_outage'] = quiet >= 3
        report['speed_after_mps'] = after['robot']['linearSpeedMps']
        report['mission_state'] = persisted['state']
    except BaseException as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        if stopped:
            subprocess.run(['docker.exe','start','mission-control-api-1'],
                           stdout=subprocess.DEVNULL,timeout=30)
        required = {'moving_before_outage','mission_failed_after_restart',
                    'robot_disarmed_after_restart','new_session_requires_rearm',
                    'measured_stop_after_outage'}
        report['passed'] = (report['error'] is None and set(report['checks']) == required and
                            all(report['checks'].values()))
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report))
    if not report['passed']: raise SystemExit(1)


if __name__ == '__main__': main()
