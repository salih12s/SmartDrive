"""Process boundary and result checks for the Gazebo-only Mission Control adapter."""
import json
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'gateway'))
from delivery_gateway import DeliveryGateway  # noqa: E402


@pytest.fixture
def running(tmp_path):
    gateway = DeliveryGateway.__new__(DeliveryGateway)
    gateway.loaded = False
    gateway.deadline = time.monotonic()+60
    gateway.active = dict(missionId='first', id='a', phase='pickup')
    gateway.out = tmp_path
    gateway.post = Mock(return_value=None)
    gateway.process = subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.readline()'],
                                       start_new_session=True, stdin=subprocess.PIPE, text=True)
    worker = gateway.process
    try:
        yield gateway
    finally:
        if worker.poll() is None:
            worker.kill()
        worker.wait()
        worker.stdin.close()


def test_cancel_is_scoped_to_mission(running):
    worker = running.process
    running.handle(dict(kind='cancel', missionId='earlier'))
    assert worker.poll() is None
    running.handle(dict(kind='cancel', missionId='first'))
    assert worker.poll() is not None and running.active is None
    running.post.assert_not_called()


def test_delivery_needs_pickup_and_matching_mission(running):
    dropoff = dict(kind='navigate', phase='dropoff', id='b', missionId='first', x=1.6, y=0, yaw=0)
    with pytest.raises(RuntimeError):
        running.handle(dropoff)
    (running.out/'loaded.json').write_text('{}')
    running.poll()
    running.post.assert_called_with('result', commandId='a', status='LOADED')
    for changes in (dict(missionId='second'), dict(x=1.5), dict(kind='unknown')):
        with pytest.raises(RuntimeError):
            running.handle(dropoff | changes)
    running.handle(dropoff)
    running.process.wait(timeout=5)
    (running.out/'result.json').write_text(json.dumps({'passed': True}))
    running.poll()
    running.post.assert_called_with('result', commandId='b', status='DELIVERED', error=None)


def test_api_loss_stops_worker(running):
    worker = running.process
    running.post.side_effect = [None, ConnectionError('API unavailable')]
    with pytest.raises(ConnectionError):
        running.run()
    assert worker.poll() is not None


def test_zero_exit_without_evidence_is_failure(running):
    running.process.stdin.write('exit\n')
    running.process.stdin.flush()
    running.process.wait(timeout=5)
    running.poll()
    running.post.assert_called_with('result', commandId='a', status='FAILED', error='See worker.log')


def test_expired_worker_is_stopped(running):
    worker = running.process
    running.deadline = time.monotonic()-1
    running.poll()
    assert worker.poll() is not None
    running.post.assert_called_with('result', commandId='a', status='FAILED', error='V2 simulation timeout')
