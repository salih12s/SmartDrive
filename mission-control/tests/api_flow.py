"""PostgreSQL/API integration using an emulated gateway; never claim Gazebo coverage."""
import argparse
import json
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path


def env_file(path):
    return dict(line.strip().split('=', 1) for line in path.read_text().splitlines()
                if line.strip() and not line.startswith('#'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', default='http://127.0.0.1:8080')
    parser.add_argument('--env', type=Path, default=Path('mission-control/.env'))
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    keys = env_file(args.env)
    checks = {}
    data = {'category': 'API + PostgreSQL + emulated gateway', 'checks': checks,
            'error': None, 'passed': False}

    def request(path, role='operator', body=None, key=None, expected=200):
        headers = {'X-Gateway-Key' if role == 'gateway' else 'X-Api-Key':
                   keys['MISSION_GATEWAY_KEY' if role == 'gateway' else 'MISSION_OPERATOR_KEY']}
        if key: headers['Idempotency-Key'] = key
        if body is not None: headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(args.base + path,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers=headers, method='POST' if body is not None else 'GET')
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                code, raw = response.status, response.read()
        except urllib.error.HTTPError as exc:
            code, raw = exc.code, exc.read()
        if code != expected:
            raise AssertionError(f'{path}: HTTP {code}, expected {expected}: {raw[:250]!r}')
        return json.loads(raw) if raw else None

    def post(path, body=None, role='operator', key=None, expected=200):
        return request(path, role, body if body is not None else {}, key, expected)

    def state(): return request('/api/state')
    def mission(mission_id):
        return next(x for x in state()['missions'] if x['id'] == mission_id)
    session = str(uuid.uuid4())
    try:
        end = time.monotonic() + 90
        while True:
            try:
                with urllib.request.urlopen(args.base + '/health', timeout=2) as response:
                    if response.status == 200: break
            except (OSError, TimeoutError): pass
            if time.monotonic() > end: raise TimeoutError('API health')
            time.sleep(1)
        checks['authentication'] = request('/api/state', expected=200) is not None
        post('/api/gateway/register', {'sessionId': session, 'backend': 'stm32'}, 'gateway', expected=403)
        checks['physical_backend_rejected'] = True
        post('/api/gateway/register', {'sessionId': session, 'backend': 'gazebo'}, 'gateway')
        checks['reconnect_disarmed'] = state()['robot']['armed'] is False
        post('/api/gateway/heartbeat', {'sessionId': session}, 'gateway')
        post('/api/robot/arm')

        unique = uuid.uuid4().hex
        a = post('/api/missions', {'pickupStationId': 'pickup-west', 'dropoffStationId': 'dropoff-east', 'priority': 50},
                 key=unique + '-a')
        b = post('/api/missions', {'pickupStationId': 'pickup-east', 'dropoffStationId': 'dropoff-west', 'priority': 10},
                 key=unique + '-b')
        c = post('/api/missions', {'pickupStationId': 'pickup-west', 'dropoffStationId': 'dropoff-east', 'priority': 90},
                 key=unique + '-c')
        again = post('/api/missions', {'pickupStationId': 'pickup-west', 'dropoffStationId': 'dropoff-east', 'priority': 50},
                     key=unique + '-a')
        post('/api/missions', {'pickupStationId': 'pickup-west', 'dropoffStationId': 'dropoff-east', 'priority': 51},
             key=unique + '-a', expected=409)
        checks['idempotency'] = a['id'] == again['id']
        checks['concurrent_assignment_prevented'] = (mission(a['id'])['state'] == 'NAVIGATING_TO_PICKUP' and
                                                      mission(b['id'])['state'] == 'QUEUED' and
                                                      mission(c['id'])['state'] == 'QUEUED')
        command = post('/api/gateway/claim', {'sessionId': session}, 'gateway')
        checks['pickup_command'] = command['missionId'] == a['id'] and command['phase'] == 'pickup'
        post('/api/gateway/feedback', {'sessionId': session, 'commandId': command['id'],
                                      'distanceRemainingM': 1.2, 'navigationTimeS': 8.0}, 'gateway')
        checks['feedback'] = mission(a['id'])['lastDistanceRemainingM'] == 1.2
        post('/api/gateway/result', {'sessionId': session, 'commandId': command['id'],
                                    'status': 'SUCCEEDED', 'error': None}, 'gateway')
        checks['load_wait'] = mission(a['id'])['state'] == 'WAITING_FOR_LOAD'
        post(f"/api/missions/{a['id']}/confirm-load")
        drop = post('/api/gateway/claim', {'sessionId': session}, 'gateway')
        checks['dropoff_command'] = drop['phase'] == 'dropoff' and drop['missionId'] == a['id']
        post('/api/gateway/result', {'sessionId': session, 'commandId': drop['id'],
                                    'status': 'SUCCEEDED', 'error': None}, 'gateway')
        checks['unload_wait'] = mission(a['id'])['state'] == 'WAITING_FOR_UNLOAD'
        post(f"/api/missions/{a['id']}/confirm-unload")
        checks['completed_and_history'] = (mission(a['id'])['state'] == 'COMPLETED' and
                                           mission(a['id'])['completedAt'] is not None)
        checks['priority_queue'] = (mission(c['id'])['state'] == 'NAVIGATING_TO_PICKUP' and
                                    mission(b['id'])['state'] == 'QUEUED')

        old = post('/api/gateway/claim', {'sessionId': session}, 'gateway')
        post(f"/api/missions/{c['id']}/cancel")
        cancel = post('/api/gateway/claim', {'sessionId': session}, 'gateway')
        checks['cancel_command_and_disarm'] = (cancel['kind'] == 'cancel' and
                                               mission(c['id'])['state'] == 'CANCELLED' and
                                               state()['robot']['armed'] is False)
        post('/api/gateway/result', {'sessionId': session, 'commandId': old['id'],
                                    'status': 'SUCCEEDED', 'error': None}, 'gateway')
        checks['stale_result_ignored'] = mission(c['id'])['state'] == 'CANCELLED'
        checks['no_automatic_next_after_cancel'] = mission(b['id'])['state'] == 'QUEUED'
        post('/api/robot/arm')
        fail_command = post('/api/gateway/claim', {'sessionId': session}, 'gateway')
        post('/api/gateway/result', {'sessionId': session, 'commandId': fail_command['id'],
                                    'status': 'ABORTED', 'error': '208 NO_VALID_PATH'}, 'gateway')
        checks['unreachable_failed_and_disarmed'] = (mission(b['id'])['state'] == 'FAILED' and
                                                     state()['robot']['armed'] is False)
        d = post('/api/missions', {'pickupStationId': 'pickup-west', 'dropoffStationId': 'dropoff-east', 'priority': 20},
                 key=unique + '-d')
        post('/api/robot/arm')
        replacement = str(uuid.uuid4())
        post('/api/gateway/register', {'sessionId': replacement, 'backend': 'gazebo'}, 'gateway')
        post('/api/gateway/heartbeat', {'sessionId': session}, 'gateway', expected=409)
        checks['reconnect_fails_active_and_disarms'] = (mission(d['id'])['state'] == 'FAILED' and
                                                       state()['robot']['armed'] is False)
        e = post('/api/missions', {'pickupStationId': 'pickup-west', 'dropoffStationId': 'dropoff-east', 'priority': 30},
                 key=unique + '-e')
        checks['no_automatic_motion_on_reconnect'] = mission(e['id'])['state'] == 'QUEUED'
        post('/api/robot/arm')
        checks['explicit_rearm_dispatch'] = mission(e['id'])['state'] == 'NAVIGATING_TO_PICKUP'
        # No more heartbeats: the real server watchdog must fail this mission.
        time.sleep(8.0)
        checks['heartbeat_timeout'] = (mission(e['id'])['state'] == 'FAILED' and
                                       state()['robot']['status'] == 'OFFLINE')
        fault_session = str(uuid.uuid4())
        post('/api/gateway/register', {'sessionId': fault_session, 'backend': 'gazebo'}, 'gateway')
        f = post('/api/missions', {'pickupStationId': 'pickup-west', 'dropoffStationId': 'dropoff-east', 'priority': 30},
                 key=unique + '-f')
        post('/api/robot/arm')
        post('/api/gateway/claim', {'sessionId': fault_session}, 'gateway')
        post('/api/gateway/telemetry', {'sessionId': fault_session, 'x': 0, 'y': 0, 'yaw': 0,
             'linearSpeedMps': 0, 'angularSpeedRadps': 0, 'route': [],
             'diagnostics': {'drive': 'ERROR: encoder lost'},
             'observedAt': datetime.now(timezone.utc).isoformat()}, 'gateway')
        snapshot = state()
        checks['diagnostic_fault_latched'] = (mission(f['id'])['state'] == 'FAILED' and
            snapshot['robot']['status'] == 'FAULT' and not snapshot['robot']['armed'] and
            any(event['type'] == 'diagnostic_fault' for event in snapshot['events']))
        data['ids'] = {'completed': a['id'], 'cancelled': c['id'],
                       'unreachable': b['id'], 'reconnected': d['id'], 'timed_out': e['id'],
                       'diagnostic_fault': f['id']}
    except BaseException as exc:
        data['error'] = f'{type(exc).__name__}: {exc}'
    required = {'authentication', 'physical_backend_rejected', 'reconnect_disarmed',
                'idempotency', 'concurrent_assignment_prevented', 'pickup_command',
                'feedback', 'load_wait', 'dropoff_command', 'unload_wait',
                'completed_and_history', 'priority_queue', 'cancel_command_and_disarm',
                'stale_result_ignored', 'no_automatic_next_after_cancel',
                'unreachable_failed_and_disarmed', 'reconnect_fails_active_and_disarms',
                'no_automatic_motion_on_reconnect', 'explicit_rearm_dispatch',
                'heartbeat_timeout', 'diagnostic_fault_latched'}
    data['passed'] = data['error'] is None and set(checks) == required and all(checks.values())
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(data, indent=2) + '\n')
    print(json.dumps({'passed': data['passed'], 'error': data['error'], 'checks': checks}))
    if not data['passed']: raise SystemExit(1)


if __name__ == '__main__': main()
