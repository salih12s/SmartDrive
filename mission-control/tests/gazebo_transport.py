"""Real simulator/Nav2 transport cycles through Mission Control."""
import argparse
import json
import math
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from api_flow import env_file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report-dir', type=Path, required=True)
    parser.add_argument('--wall-timeout-s', type=float, default=300)
    parser.add_argument('--missions', type=int, choices=(1, 3), default=3)
    parser.add_argument('--backend', choices=('gazebo', 'isaac'), default='gazebo')
    parser.add_argument('--api', default='http://127.0.0.1:8080')
    parser.add_argument('--env', type=Path, default=Path('mission-control/.env'))
    args = parser.parse_args()
    args.report_dir.mkdir(parents=True, exist_ok=True)
    env = env_file(args.env)
    key = env['MISSION_OPERATOR_KEY']
    base = args.api

    def call(path, data=None, idempotency=None):
        headers = {'X-Api-Key': key, 'Content-Type': 'application/json'}
        if idempotency: headers['Idempotency-Key'] = idempotency
        request = urllib.request.Request(base + path,
            data=json.dumps(data).encode() if data is not None else None,
            method='POST' if data is not None else 'GET', headers=headers)
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.loads(response.read())

    def snapshot(): return call('/api/state')
    def get_mission(mission_id):
        snap = snapshot()
        return next(x for x in snap['missions'] if x['id'] == mission_id), snap

    def wait_state(mission_id, target, timeout):
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            mission, snap = get_mission(mission_id)
            if mission['state'] == target: return mission, snap, time.monotonic() - start
            if mission['state'] in ('FAILED', 'CANCELLED'):
                raise RuntimeError(f"mission {mission_id} ended {mission['state']}: {mission['failureReason']}")
            time.sleep(1)
        raise TimeoutError(f'{target} after {timeout} wall seconds')

    report = {'category': f'REAL {args.backend} + RevF1 + ROS 2/Nav2 + Mission Gateway',
              'missions': [], 'required': args.missions, 'error': None, 'passed': False}
    pairs = [('pickup-west', 'dropoff-east'), ('pickup-east', 'dropoff-west'),
             ('pickup-west', 'dropoff-east')][:args.missions]
    try:
        start = time.monotonic()
        while True:
            snap = snapshot()
            robot = snap['robot']
            if (robot['backend'] == args.backend and robot['status'] != 'OFFLINE' and
                    robot['x'] is not None and snap['mapAvailable']):
                break
            if time.monotonic() - start > 120: raise TimeoutError('Gazebo gateway/map/pose startup')
            time.sleep(1)
        report['startup'] = {'backend': robot['backend'], 'robot_status': robot['status'],
                             'map_available': snap['mapAvailable'], 'pose_xy': [robot['x'], robot['y']]}
        if any(x['state'] in ('QUEUED', 'ASSIGNED', 'NAVIGATING_TO_PICKUP',
                'WAITING_FOR_LOAD', 'NAVIGATING_TO_DROPOFF', 'WAITING_FOR_UNLOAD')
                for x in snap['missions']):
            raise RuntimeError('Pre-existing active/queued missions: use an isolated test database')
        call('/api/robot/arm', {})
        for index, (pickup, dropoff) in enumerate(pairs, 1):
            row = {'index': index, 'pickup': pickup, 'dropoff': dropoff, 'passed': False,
                   'checks': {}, 'error': None}
            start_wall = time.monotonic()
            try:
                before = snapshot()['robot']
                mission = call('/api/missions', {'pickupStationId': pickup,
                    'dropoffStationId': dropoff, 'priority': 50}, str(uuid.uuid4()))
                row['mission_id'] = mission['id']
                arrived, snap, row['pickup_wall_s'] = wait_state(mission['id'],
                    'WAITING_FOR_LOAD', args.wall_timeout_s)
                station = next(x for x in snap['stations'] if x['id'] == pickup)
                robot = snap['robot']
                row['pickup_error_amcl_m'] = math.dist((robot['x'], robot['y']),
                                                      (station['x'], station['y']))
                row['checks']['pickup_nav2'] = row['pickup_error_amcl_m'] < 0.45
                call(f"/api/missions/{mission['id']}/confirm-load", {})
                arrived, snap, row['dropoff_wall_s'] = wait_state(mission['id'],
                    'WAITING_FOR_UNLOAD', args.wall_timeout_s)
                station = next(x for x in snap['stations'] if x['id'] == dropoff)
                robot = snap['robot']
                row['dropoff_error_amcl_m'] = math.dist((robot['x'], robot['y']),
                                                       (station['x'], station['y']))
                row['checks']['dropoff_nav2'] = row['dropoff_error_amcl_m'] < 0.45
                row['checks']['telemetry_from_ros'] = (robot['telemetryAt'] is not None and
                    robot['x'] is not None and robot['linearSpeedMps'] is not None)
                row['checks']['map_from_ros'] = snap['mapAvailable']
                call(f"/api/missions/{mission['id']}/confirm-unload", {})
                final, snap = get_mission(mission['id'])
                row['checks']['operator_confirmations'] = final['state'] == 'COMPLETED'
                row['task_duration_wall_s'] = time.monotonic() - start_wall
                row['started_at'] = final['startedAt']
                row['completed_at'] = final['completedAt']
                row['start_pose_amcl_xy'] = [before['x'], before['y']]
                row['end_pose_amcl_xy'] = [robot['x'], robot['y']]
                row['passed'] = (set(row['checks']) == {'pickup_nav2', 'dropoff_nav2',
                    'telemetry_from_ros', 'map_from_ros', 'operator_confirmations'} and
                    all(row['checks'].values()))
            except BaseException as exc:
                row['error'] = f'{type(exc).__name__}: {exc}'
                if 'mission_id' in row:
                    try: call(f"/api/missions/{row['mission_id']}/cancel", {})
                    except Exception: pass
            (args.report_dir / f'mission-{index:02d}.json').write_text(json.dumps(row, indent=2) + '\n')
            report['missions'].append(row)
            print('MISSION ' + json.dumps(row), flush=True)
            if not row['passed']: break
    except BaseException as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    report['passed'] = (report['error'] is None and len(report['missions']) == args.missions and
                        all(x['passed'] for x in report['missions']))
    (args.report_dir / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print('SIM_TRANSPORT ' + json.dumps(report), flush=True)
    if not report['passed']: raise SystemExit(1)


if __name__ == '__main__': main()
