"""Real Gazebo Nav2 cancel, measured stop, and unreachable target regression."""
import argparse
import json
import time
import urllib.request
import uuid
from pathlib import Path

from api_flow import env_file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--unreachable-station', default='pickup-unreachable-test')
    args = parser.parse_args()
    key = env_file(Path('mission-control/.env'))['MISSION_OPERATOR_KEY']
    base = 'http://127.0.0.1:8080'

    def call(path, body=None, idem=None):
        h = {'X-Api-Key': key, 'Content-Type': 'application/json'}
        if idem: h['Idempotency-Key'] = idem
        req = urllib.request.Request(base + path, headers=h,
            data=json.dumps(body).encode() if body is not None else None,
            method='POST' if body is not None else 'GET')
        with urllib.request.urlopen(req, timeout=5) as response: return json.load(response)

    def state(): return call('/api/state')
    def mission(snapshot, mission_id):
        return next(m for m in snapshot['missions'] if m['id'] == mission_id)

    checks = {}
    report = {'category': 'REAL Gazebo/Nav2 Mission Control safety scenarios',
              'checks': checks, 'error': None, 'passed': False}
    try:
        snap = state()
        if snap['robot']['status'] == 'OFFLINE' or not snap['mapAvailable']:
            raise RuntimeError('Gazebo gateway/map unavailable')
        if any(x['state'] in ('QUEUED', 'ASSIGNED', 'NAVIGATING_TO_PICKUP',
                'WAITING_FOR_LOAD', 'NAVIGATING_TO_DROPOFF', 'WAITING_FOR_UNLOAD') for x in snap['missions']):
            raise RuntimeError('Pre-existing mission blocks safety test')
        if not any(x['id'] == args.unreachable_station for x in snap['stations']):
            raise RuntimeError('Unreachable test station fixture missing')
        if not snap['robot']['armed']: call('/api/robot/arm', {})
        move = call('/api/missions', {'pickupStationId': 'pickup-west',
            'dropoffStationId': 'dropoff-east', 'priority': 50}, str(uuid.uuid4()))
        report['cancel_mission_id'] = move['id']
        deadline = time.monotonic() + 40
        while True:
            snap = state()
            if abs(snap['robot']['linearSpeedMps'] or 0) > 0.08: break
            if time.monotonic() > deadline: raise TimeoutError('robot did not move before cancel')
            time.sleep(0.3)
        checks['moving_before_cancel'] = True
        call(f"/api/missions/{move['id']}/cancel", {})
        start = time.monotonic()
        consecutive = 0
        while time.monotonic() - start < 15:
            snap = state()
            speed = abs(snap['robot']['linearSpeedMps'] or 0)
            consecutive = consecutive + 1 if speed < 0.025 else 0
            if consecutive >= 3: break
            time.sleep(0.5)
        checks['cancelled_and_disarmed'] = (mission(snap, move['id'])['state'] == 'CANCELLED'
                                             and snap['robot']['armed'] is False)
        checks['measured_stop_after_cancel'] = consecutive >= 3
        report['stop_wall_s'] = time.monotonic() - start
        report['final_linear_speed_mps'] = snap['robot']['linearSpeedMps']

        call('/api/robot/arm', {})
        blocked = call('/api/missions', {'pickupStationId': args.unreachable_station,
            'dropoffStationId': 'dropoff-east', 'priority': 50}, str(uuid.uuid4()))
        report['unreachable_mission_id'] = blocked['id']
        deadline = time.monotonic() + 120
        while True:
            snap = state()
            current = mission(snap, blocked['id'])
            if current['state'] in ('FAILED', 'CANCELLED', 'COMPLETED'): break
            if time.monotonic() > deadline: raise TimeoutError('unreachable Nav2 goal')
            time.sleep(1)
        report['unreachable_result'] = {'state': current['state'],
                                        'reason': current['failureReason']}
        checks['unreachable_nav2_aborted'] = (current['state'] == 'FAILED' and
            'ABORTED' in (current['failureReason'] or ''))
        checks['failure_disarmed'] = snap['robot']['armed'] is False
    except BaseException as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    required = {'moving_before_cancel', 'cancelled_and_disarmed',
                'measured_stop_after_cancel', 'unreachable_nav2_aborted', 'failure_disarmed'}
    report['passed'] = (report['error'] is None and set(checks) == required and all(checks.values()))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    if not report['passed']: raise SystemExit(1)


if __name__ == '__main__': main()
