"""Cancellation and malformed telemetry regressions without ROS nodes or simulators."""

from io import BytesIO
import json
from pathlib import Path
import queue
import sys
import threading
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'mission-control/gateway'))
import mission_gateway
from mission_gateway import ApiClient, MissionGateway


def test_operator_cancel_before_acceptance_cancels_late_goal():
    gateway = MissionGateway.__new__(MissionGateway)
    gateway.active_command, gateway.goal_handle, gateway.cancel_sent = 'pickup', None, False
    gateway.cancel_client = Mock()
    gateway.halt_requested = threading.Event()
    gateway.outbound = queue.Queue()
    gateway.execute({'kind': 'cancel'})
    gateway.cancel_client.call_async.assert_called_once()

    response = Mock()
    handle = response.result.return_value
    handle.accepted = True
    gateway.accepted('pickup', response)
    gateway.cancel_active()
    handle.cancel_goal_async.assert_called_once()
    assert gateway.active_command == 'pickup'

    result = Mock()
    result.result.return_value.status = mission_gateway.GoalStatus.STATUS_CANCELED
    gateway.finished('pickup', result)
    assert gateway.active_command is None
    assert gateway.outbound.get_nowait()[1]['status'] == 'CANCELED'


def test_nonfinite_telemetry_requests_halt_before_retry(monkeypatch):
    gateway = MissionGateway.__new__(MissionGateway)
    gateway.shutdown = threading.Event()
    gateway.halt_requested = threading.Event()
    gateway.connected, gateway.session = True, 'test'
    gateway.lock = threading.Lock()
    gateway.pose, gateway.velocity = (float('nan'), 0, 0), (0, 0)
    gateway.route = gateway.diagnostics = None
    gateway.api = ApiClient.__new__(ApiClient)
    gateway.api.base, gateway.api.key = 'http://localhost', 'test'
    logger = Mock()
    monkeypatch.setattr(MissionGateway, 'get_logger', lambda self: logger)
    # The heartbeat succeeds. Strict JSON encoding fails before a second HTTP call.
    request = Mock(return_value=BytesIO())
    monkeypatch.setattr(mission_gateway.urllib.request, 'urlopen', request)

    def retry(_):
        assert gateway.halt_requested.is_set()
        assert not gateway.connected
        gateway.shutdown.set()

    monkeypatch.setattr(mission_gateway.time, 'sleep', retry)
    gateway.worker()
    request.assert_called_once()
    logger.error.assert_called_once()


def test_reconnect_waits_for_goal_to_finish(monkeypatch):
    gateway = MissionGateway.__new__(MissionGateway)
    gateway.halt_requested = threading.Event()
    gateway.halt_requested.set()
    gateway.halt_done = threading.Event()
    gateway.shutdown = threading.Event()
    gateway.identity_violation = gateway.cancel_sent = False
    gateway.active_command, gateway.goal_handle = 'pickup', Mock()
    gateway.inbound = queue.Queue()
    gateway.outbound = queue.Queue()
    monkeypatch.setattr(MissionGateway, 'cancel_all_on_startup', Mock())
    monkeypatch.setattr(MissionGateway, 'worker', Mock())
    monkeypatch.setattr(mission_gateway.rclpy, 'ok', Mock(side_effect=[True, True, False]))

    def spin_once(node, timeout_sec):
        if node.cancel_sent:
            assert not node.halt_done.is_set()
            result = Mock()
            result.result.return_value.status = mission_gateway.GoalStatus.STATUS_CANCELED
            node.finished('pickup', result)

    monkeypatch.setattr(mission_gateway.rclpy, 'spin_once', spin_once)
    gateway.run()
    assert gateway.halt_done.is_set()


def test_factory_cancel_after_loading_before_dropoff(tmp_path, monkeypatch):
    # Import the source worker protocol without requiring an installed V3 overlay.
    import ament_index_python.packages
    monkeypatch.setattr(ament_index_python.packages, 'get_package_prefix', lambda _: str(tmp_path))
    monkeypatch.syspath_prepend(str(ROOT / 'src/smartdrive_manipulation/scripts'))
    import factory_gateway

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('MISSION_BACKEND', 'gazebo-v3')
    monkeypatch.setattr(factory_gateway, 'ApiClient', Mock())
    gateway = factory_gateway.FactoryGateway()
    gateway.out.joinpath('status.json').write_text('{}')
    x, y = factory_gateway.DOCKS['A']
    claims = iter([
        dict(kind='navigate', phase='pickup', id='pickup', missionId='first', x=x, y=y, yaw=0),
        dict(kind='cancel', missionId='old'),
        dict(kind='cancel', missionId='first'),
    ])

    def reply(method, **fields):
        if method == 'claim':
            return next(claims)
        if method == 'result':
            assert fields['status'] == 'LOADED'

    gateway.post = Mock(side_effect=reply)
    process = Mock()
    process.poll.return_value = None
    monkeypatch.setattr(factory_gateway.subprocess, 'Popen', Mock(return_value=process))
    stop = Mock()
    monkeypatch.setattr(factory_gateway, 'stop', stop)

    def worker_step(_):
        path = gateway.out / 'command.json'
        if path.exists():
            cmd = json.loads(path.read_text())
            path.unlink()
            factory_gateway.write(gateway.out / 'result.json', dict(commandId=cmd['id'], status='LOADED'))

    monkeypatch.setattr(factory_gateway.time, 'sleep', worker_step)
    with pytest.raises(SystemExit, match='Cancelled'):
        gateway.run()
    assert next(claims, None) is None
    assert (gateway.out / 'shutdown').exists()
    stop.assert_called_once_with(process)
