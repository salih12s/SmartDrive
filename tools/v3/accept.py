"""Exercise one isolated Mission Control V3 queue with a fresh simulated world."""

import argparse
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4


def check_stop(call, enqueue, count):
    # End this dedicated test session with a simulated operator stop.
    a, b, c = ('abc'[i % 3] for i in range(count, count + 3))
    active = enqueue(a, b)
    dependent = enqueue(b, c)
    call('robot/arm', {})
    try:
        if not any(
            m['id'] == active and m['state'] == 'NAVIGATING_TO_PICKUP' for m in call()['missions']
        ):
            raise RuntimeError('Expected active pickup')
    finally:
        call('robot/disarm', {})
    stopped = call()
    states = {m['id']: m['state'] for m in stopped['missions']}
    if (
        states[active] != 'FAILED'
        or states[dependent] != 'CANCELLED'
        or stopped['pendingMissions']
        or stopped['robot']['armed']
    ):
        raise RuntimeError('Dependent transfer survived operator stop')
    print('Disarm and dependency checks passed', flush=True)


def connect(profile):
    port = {'gazebo-v3': 8087, 'isaac-v3': 8088}[profile]
    env = Path('build/acceptance/profiles') / profile / '.env'
    headers = {
        'X-Api-Key': dict(line.split('=', 1) for line in env.read_text().splitlines())[
            'MISSION_OPERATOR_KEY'
        ],
        'Content-Type': 'application/json',
    }

    def call(path='state', data=None):
        req = Request(
            f'http://127.0.0.1:{port}/api/' + path,
            data=None if data is None else json.dumps(data).encode(),
            headers={**headers, 'Idempotency-Key': str(uuid4())},
        )
        with urlopen(req, timeout=10) as response:
            return json.loads(response.read() or b'null')

    def enqueue(source, target):
        return call(
            'missions', dict(pickupStationId='v3-' + source, dropoffStationId='v3-' + target, priority=0)
        )['id']

    return call, enqueue


def run(profile, count, check_disarm=False):
    call, enqueue = connect(profile)
    state = call()
    if (
        state['backend'] != profile
        or state['pendingMissions']
        or state['robot']['armed']
        or state['robot']['status'] != 'IDLE'
        or state['nextSource'] != 'v3-a'
    ):
        raise RuntimeError('Start an empty, online, disarmed V3 session first')
    # A broken dependency must not create a mission.
    try:
        enqueue('b', 'c')
    except HTTPError as exc:
        if exc.code != 409:
            raise
    else:
        raise RuntimeError('Invalid pickup was queued')
    first = enqueue('a', 'b')
    enqueue('b', 'c')
    call('missions/' + first + '/cancel', {})
    if call()['pendingMissions']:
        raise RuntimeError('Unreachable pickup after cancellation')
    ids = []
    for i in range(count):
        ids.append(enqueue('abc'[i % 3], 'bca'[i % 3]))
    call('robot/arm', {})
    end = time.monotonic() + count * 420
    previous = -1
    while time.monotonic() < end:
        state = call()
        jobs = {m['id']: m['state'] for m in state['missions'] if m['id'] in ids}
        completed = list(jobs.values()).count('COMPLETED')
        if completed != previous:
            print(completed, '/', count, flush=True)
            previous = completed
        if (
            len(jobs) != count
            or any(s in ('FAILED', 'CANCELLED') for s in jobs.values())
            or state['robot']['status'] == 'OFFLINE'
        ):
            raise RuntimeError('Mission did not complete. Inspect the worker log.')
        if completed == count:
            call('robot/disarm', {})
            result = dict(
                backend=profile, missions=jobs, diagnostics=json.loads(state['robot']['diagnosticsJson'])
            )
            (Path('build/v3') / (profile + '-acceptance.json')).write_text(json.dumps(result, indent=2))
            if check_disarm:
                check_stop(call, enqueue, count)
            return
        time.sleep(0.5)
    raise TimeoutError('Acceptance timeout')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('profile', choices=['isaac-v3', 'gazebo-v3'])
    p.add_argument('count', type=int, choices=range(1, 101), metavar='1..100')
    p.add_argument(
        '--check-disarm',
        action='store_true',
        help='Finish with an operator stop during an extra pickup. Restart the gateway afterwards.',
    )
    args = p.parse_args()
    run(args.profile, args.count, args.check_disarm)
