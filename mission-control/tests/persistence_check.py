"""Verify database history and disarmed state after an API container restart."""
import argparse
import json
import urllib.request
from pathlib import Path

from api_flow import env_file


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--mission-id', required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--api', default='http://127.0.0.1:8080')
    p.add_argument('--env', type=Path, default=Path('mission-control/.env'))
    args = p.parse_args()
    key = env_file(args.env)['MISSION_OPERATOR_KEY']
    report = {'category': 'PostgreSQL persistence after real API restart',
              'checks': {}, 'error': None, 'passed': False}
    try:
        req = urllib.request.Request(args.api.rstrip('/') + '/api/state', headers={'X-Api-Key': key})
        with urllib.request.urlopen(req, timeout=5) as response:
            state = json.load(response)
        mission = next(x for x in state['missions'] if x['id'] == args.mission_id)
        robot = state['robot']
        report['checks'] = {
            'completed_mission_persisted': mission['state'] == 'COMPLETED' and mission['completedAt'] is not None,
            'history_persisted': any(x['missionId'] == args.mission_id and x['type'] == 'unload_confirmed'
                                     for x in state['events']),
            'robot_disarmed_on_restart': robot['armed'] is False,
            'robot_offline_until_registration': robot['status'] == 'OFFLINE' and robot['gatewaySessionId'] is None,
            'no_active_mission': not any(x['state'] in ('ASSIGNED', 'NAVIGATING_TO_PICKUP',
                'WAITING_FOR_LOAD', 'NAVIGATING_TO_DROPOFF', 'WAITING_FOR_UNLOAD') for x in state['missions'])
        }
        report['mission_id'] = args.mission_id
    except BaseException as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    report['passed'] = (report['error'] is None and len(report['checks']) == 5 and
                        all(report['checks'].values()))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    if not report['passed']: raise SystemExit(1)


if __name__ == '__main__': main()
