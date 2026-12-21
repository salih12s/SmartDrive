"""SmartDrive V1 Mission Control bridge. Runs only with Gazebo/Isaac Nav2."""
import json
import math
import os
import queue
import threading
import time
import urllib.request
import uuid

import rclpy
from action_msgs.msg import GoalStatus
from action_msgs.srv import CancelGoal
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import PoseWithCovarianceStamped, PoseStamped
from lifecycle_msgs.msg import State
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import OccupancyGrid, Odometry, Path
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener


class ApiClient:
    def __init__(self):
        self.base = os.environ["MISSION_API_URL"].rstrip("/")
        self.key = os.environ["MISSION_GATEWAY_KEY"]

    def post(self, path, data):
        body = json.dumps(data, allow_nan=False).encode()
        request = urllib.request.Request(
            self.base + path, data=body, method="POST",
            headers={"Content-Type": "application/json", "X-Gateway-Key": self.key})
        with urllib.request.urlopen(request, timeout=3.0) as response:
            raw = response.read()
            return json.loads(raw) if raw else None


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y),
                      1 - 2 * (q.y * q.y + q.z * q.z))


class MissionGateway(Node):
    def __init__(self, backend):
        super().__init__("smartdrive_mission_gateway")
        self.backend = backend
        self.session = str(uuid.uuid4())
        self.api = ApiClient()
        self.action = ActionClient(self, NavigateToPose, "/navigate_to_pose")
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self, spin_thread=False)
        self.cancel_client = self.create_client(CancelGoal, "/navigate_to_pose/_action/cancel_goal")
        self.navigator_state = self.create_client(GetState, "/bt_navigator/get_state")
        self.outbound = queue.Queue()
        self.latest_feedback = None
        self.inbound = queue.Queue()
        self.lock = threading.Lock()
        self.halt_requested = threading.Event()
        self.halt_done = threading.Event()
        self.shutdown = threading.Event()
        self.connected = False
        self.goal_handle = None
        self.active_command = None
        self.cancel_sent = False
        self.pose = (None, None, None)
        self.velocity = (None, None)
        self.route = None
        self.diagnostics = None
        self.map_pending = None
        self.identity_seen = False
        self.identity_violation = False
        identity_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                                  reliability=ReliabilityPolicy.RELIABLE)
        self.create_subscription(String, "/smartdrive/backend", self.on_backend, identity_qos)
        self.create_subscription(PoseWithCovarianceStamped, "/amcl_pose", self.on_pose, 10)
        self.create_subscription(Odometry, "/odometry/filtered", self.on_odom, 10)
        self.create_subscription(Path, "/plan", self.on_path, 10)
        self.create_subscription(DiagnosticArray, "/diagnostics", self.on_diagnostics, 10)
        map_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                             reliability=ReliabilityPolicy.RELIABLE)
        self.create_subscription(OccupancyGrid, "/map", self.on_map, map_qos)
        self.create_timer(0.25, self.on_tf)

    def on_tf(self):
        try:
            transform = self.tf_buffer.lookup_transform('map', 'base_link', Time())
        except TransformException:
            return
        p, q = transform.transform.translation, transform.transform.rotation
        with self.lock:
            self.pose = (p.x, p.y, yaw_of(q))

    def on_pose(self, msg):
        p = msg.pose.pose
        with self.lock:
            self.pose = (p.position.x, p.position.y, yaw_of(p.orientation))

    def on_backend(self, msg):
        self.identity_seen = True
        if msg.data != self.backend or msg.data == "stm32":
            self.identity_violation = True
            self.halt_requested.set()

    def on_odom(self, msg):
        with self.lock:
            self.velocity = (msg.twist.twist.linear.x, msg.twist.twist.angular.z)

    def on_path(self, msg):
        points = [[p.pose.position.x, p.pose.position.y] for p in msg.poses]
        with self.lock:
            # Keep the full plan or clear it. A partial plan can suggest a wrong destination.
            self.route = points if len(points) <= 8192 else []

    def on_diagnostics(self, msg):
        values = {}
        for status in msg.status[:20]:
            raw_level = status.level
            level = raw_level[0] if isinstance(raw_level, (bytes, bytearray)) else int(raw_level)
            severity = {0: 'OK', 1: 'WARN', 2: 'ERROR', 3: 'STALE'}.get(level, 'UNKNOWN')
            values[status.name] = f"{severity}: {status.message}"
            for item in status.values[:2]:
                values[f"{status.name}/{item.key}"] = item.value
        with self.lock:
            self.diagnostics = values

    def on_map(self, msg):
        grid = {"width": msg.info.width, "height": msg.info.height,
                "resolution": msg.info.resolution,
                "originX": msg.info.origin.position.x,
                "originY": msg.info.origin.position.y,
                "data": list(msg.data)}
        with self.lock:
            self.map_pending = grid

    def telemetry(self):
        with self.lock:
            x, y, yaw = self.pose
            linear, angular = self.velocity
            return {"sessionId": self.session, "x": x, "y": y, "yaw": yaw,
                    "linearSpeedMps": linear, "angularSpeedRadps": angular,
                    "route": self.route, "diagnostics": self.diagnostics,
                    "observedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    def cancel_all_on_startup(self):
        deadline = time.monotonic() + 30.0
        while not self.identity_seen and time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.1)
        if not self.identity_seen or self.identity_violation:
            raise RuntimeError("Simulation backend identity missing or conflicts with STM32")
        # Lifecycle nodes can advertise the action and cancellation service
        # before activation, while the costmaps are still waiting on AMCL TF.
        deadline = time.monotonic() + 60.0
        while time.monotonic() < deadline:
            if not self.navigator_state.wait_for_service(timeout_sec=1.0):
                continue
            state = self.navigator_state.call_async(GetState.Request())
            rclpy.spin_until_future_complete(self, state, timeout_sec=1.0)
            if state.done() and state.exception() is None and state.result().current_state.id == State.PRIMARY_STATE_ACTIVE:
                break
            if not state.done():
                self.navigator_state.remove_pending_request(state)
            time.sleep(0.25)
        else:
            raise RuntimeError("Nav2 bt_navigator is not active; refusing to register")
        if self.identity_violation:
            raise RuntimeError("Simulation backend identity changed during startup")
        # A dedicated simulation ROS domain makes this all-goal cancellation safe.
        # It prevents an orphan Nav2 goal from a previous gateway process moving
        # after reconnect. No call is made to STM32 or cmd_vel topics.
        if not self.cancel_client.wait_for_service(timeout_sec=30.0):
            raise RuntimeError("Nav2 cancel service unavailable; refusing to register")
        request = CancelGoal.Request()  # zero goal UUID and zero stamp = all goals
        future = self.cancel_client.call_async(request)
        rclpy.spin_until_future_complete(self, future, timeout_sec=10.0)
        if not future.done() or future.exception() is not None:
            raise RuntimeError("Nav2 startup cancellation failed")

    def execute(self, command):
        if command["kind"] == "cancel":
            self.cancel_active()
            return
        if command["kind"] != "navigate" or self.active_command is not None:
            self.outbound.put(("result", {"commandId": command["id"],
                                          "status": "REJECTED", "error": "Gateway busy or invalid command"}))
            return
        if not self.action.server_is_ready():
            self.outbound.put(("result", {"commandId": command["id"],
                                          "status": "REJECTED", "error": "Nav2 action unavailable"}))
            return
        self.active_command = command["id"]
        self.cancel_sent = False
        goal = NavigateToPose.Goal()
        goal.pose = PoseStamped()
        goal.pose.header.frame_id = "map"
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = float(command["x"])
        goal.pose.pose.position.y = float(command["y"])
        yaw = float(command["yaw"])
        goal.pose.pose.orientation.z = math.sin(yaw / 2)
        goal.pose.pose.orientation.w = math.cos(yaw / 2)
        command_id = command["id"]
        future = self.action.send_goal_async(
            goal, feedback_callback=lambda msg, cid=command_id: self.feedback(cid, msg))
        future.add_done_callback(lambda done, cid=command_id: self.accepted(cid, done))

    def accepted(self, command_id, future):
        try:
            handle = future.result()
            if not handle.accepted:
                raise RuntimeError("Nav2 rejected goal")
            if self.active_command != command_id:
                handle.cancel_goal_async()
                return
            self.goal_handle = handle
            handle.get_result_async().add_done_callback(
                lambda done, cid=command_id: self.finished(cid, done))
            # A cancel-all request can reach Nav2 before it registers this goal.
            # Repeat cancellation against its handle even for an operator cancel.
            if self.cancel_sent or self.halt_requested.is_set():
                handle.cancel_goal_async()
                self.cancel_sent = True
        except Exception as exc:
            if self.active_command == command_id:
                self.active_command = None
            self.outbound.put(("result", {"commandId": command_id,
                                          "status": "REJECTED", "error": str(exc)}))

    def feedback(self, command_id, msg):
        if self.active_command != command_id:
            return
        data = msg.feedback
        # Nav2 may publish at controller rate. Keep only the latest sample so
        # the HTTP worker never delays a terminal result behind old feedback.
        sample = {
            "commandId": command_id,
            "distanceRemainingM": max(0.0, float(data.distance_remaining)),
            "navigationTimeS": max(0.0, data.navigation_time.sec +
                                    data.navigation_time.nanosec / 1e9)}
        with self.lock:
            self.latest_feedback = sample

    def finished(self, command_id, future):
        if self.active_command == command_id:
            self.active_command = None
            self.goal_handle = None
            self.cancel_sent = False
        try:
            result = future.result()
            status = {GoalStatus.STATUS_SUCCEEDED: "SUCCEEDED",
                      GoalStatus.STATUS_CANCELED: "CANCELED",
                      GoalStatus.STATUS_ABORTED: "ABORTED"}.get(result.status, "FAILED")
            error = str(result.result.error_code) if status != "SUCCEEDED" else None
        except Exception as exc:
            status, error = "FAILED", str(exc)
        if command_id is not None:
            self.outbound.put(("result", {"commandId": command_id,
                                          "status": status, "error": error}))

    def cancel_active(self):
        if self.cancel_sent:
            return
        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
            self.cancel_sent = True
        elif self.active_command is not None:
            # Goal accepted callback may still be pending. Stop all on this
            # dedicated simulation action server rather than letting it move.
            self.cancel_client.call_async(CancelGoal.Request())
            self.cancel_sent = True

    def worker(self):
        while not self.shutdown.is_set():
            try:
                if not self.connected:
                    if self.identity_violation or not self.identity_seen:
                        raise RuntimeError("Simulation backend identity invalid")
                    self.halt_requested.set()
                    if not self.halt_done.wait(timeout=10.0):
                        raise RuntimeError("Nav2 cancellation not acknowledged")
                    self.session = str(uuid.uuid4())
                    self.api.post("/api/gateway/register", {"sessionId": self.session,
                                                             "backend": self.backend})
                    with self.lock:
                        self.latest_feedback = None
                    while not self.outbound.empty():
                        try: self.outbound.get_nowait()
                        except queue.Empty: break
                    self.connected = True
                    self.halt_requested.clear()
                    self.halt_done.clear()
                    self.get_logger().info("Gateway registered; operator re-arm required")
                self.api.post("/api/gateway/heartbeat", {"sessionId": self.session})
                self.api.post("/api/gateway/telemetry", self.telemetry())
                with self.lock:
                    grid = self.map_pending
                    self.map_pending = None
                if grid is not None:
                    self.api.post("/api/gateway/map", {"sessionId": self.session, **grid})
                for _ in range(10):
                    try: kind, payload = self.outbound.get_nowait()
                    except queue.Empty: break
                    self.api.post("/api/gateway/" + kind,
                                  {"sessionId": self.session, **payload})
                with self.lock:
                    feedback = self.latest_feedback
                    self.latest_feedback = None
                if feedback is not None:
                    self.api.post("/api/gateway/feedback",
                                  {"sessionId": self.session, **feedback})
                command = self.api.post("/api/gateway/claim", {"sessionId": self.session})
                if command:
                    self.inbound.put(command)
                time.sleep(0.5)
            except (OSError, ValueError, RuntimeError) as exc:
                # Strict JSON encoding rejects non-finite ROS samples before HTTP.
                self.connected = False
                self.halt_requested.set()
                self.get_logger().error(f"Mission API exchange failed: {exc}")
                time.sleep(1.0)

    def run(self):
        self.cancel_all_on_startup()
        worker = threading.Thread(target=self.worker, daemon=True)
        worker.start()
        try:
            while rclpy.ok():
                rclpy.spin_once(self, timeout_sec=0.05)
                if self.identity_violation:
                    self.halt_requested.set()
                if self.halt_requested.is_set():
                    self.cancel_active()
                    if self.active_command is None:
                        self.halt_done.set()
                try: command = self.inbound.get_nowait()
                except queue.Empty: continue
                if not self.halt_requested.is_set():
                    self.execute(command)
        finally:
            self.shutdown.set()
            self.cancel_active()
            worker.join(timeout=4.0)


def main():
    backend = os.getenv("MISSION_BACKEND", "")
    if backend not in ("gazebo", "isaac"):
        raise SystemExit("MISSION_BACKEND must be gazebo or isaac; STM32 is forbidden")
    hardware_domain = os.getenv("SMARTDRIVE_HARDWARE_DOMAIN_ID")
    if hardware_domain and hardware_domain == os.getenv("ROS_DOMAIN_ID", "0"):
        raise SystemExit("Mission ROS_DOMAIN_ID must differ from the hardware domain")
    if not os.getenv("MISSION_API_URL") or not os.getenv("MISSION_GATEWAY_KEY"):
        raise SystemExit("MISSION_API_URL and MISSION_GATEWAY_KEY are required")
    rclpy.init()
    node = MissionGateway(backend)
    try: node.run()
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
