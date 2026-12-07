"""Run the isolated RevF1 Isaac Sim ROS 2 backend with wheel odometry."""
import argparse
import math
import time

from isaacsim import SimulationApp

simulation_app = SimulationApp({"headless": True, "width": 640, "height": 360,
                                "multi_gpu": False})

import isaacsim.core.experimental.utils.app as app_utils
import omni.graph.core as og
import usdrt.Sdf
from isaacsim.core.experimental.utils import stage as stage_utils
from isaacsim.core.simulation_manager import SimulationManager
from isaacsim.robot.experimental.wheeled_robots.controllers import DifferentialController
from isaacsim.robot.experimental.wheeled_robots.robots import WheeledRobot
from isaacsim.sensors.experimental.physics import IMU, IMUSensor
from isaacsim.sensors.experimental.rtx import Lidar, LidarSensor
from pxr import UsdGeom


def laser_metadata(prim):
    rate = float(prim.GetAttribute("omni:sensor:Core:scanRateBaseHz").Get() or 0)
    firing = int(prim.GetAttribute("omni:sensor:Core:patternFiringRateHz").Get() or 0)
    near = float(prim.GetAttribute("omni:sensor:Core:nearRangeM").Get() or 0)
    far = float(prim.GetAttribute("omni:sensor:Core:farRangeM").Get() or 0)
    if rate <= 0 or firing <= 0:
        raise RuntimeError("RTX LiDAR has invalid scan rate or firing rate")
    return {"horizontalFov": 360.0, "horizontalResolution": 360.0 * rate / firing,
            "depthRange": [near, far], "rotationRate": rate,
            "azimuthRange": [-180.0, 180.0]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--no-camera", action="store_true")
    parser.add_argument("--scan-cutoff-s", type=float, default=-1.0)
    args = parser.parse_args()
    app_utils.enable_extension("isaacsim.ros2.bridge")
    simulation_app.update()
    opened, stage = stage_utils.open_stage(args.scene)
    if not opened or not stage:
        raise RuntimeError("USD stage open failed")
    robot = WheeledRobot(paths="/World/Robot", wheel_dof_names=[
        "left_wheel_joint", "right_wheel_joint"])
    controller = DifferentialController(wheel_radius=0.08, wheel_base=0.52)
    laser_frame = "/World/Robot/Geometry/base_link/laser_link"
    imu_frame = "/World/Robot/Geometry/base_link/imu_link"
    camera_path = ("/World/Robot/Geometry/base_link/camera_link/"
                   "camera_optical_frame/RGB")
    for frame in (laser_frame, imu_frame, camera_path):
        if not stage.GetPrimAtPath(frame).IsValid():
            raise RuntimeError(f"Missing CAD frame or camera: {frame}")
    lidar = Lidar.create(path=laser_frame + "/RTX", config="Example_Rotary_2D",
                         tick_rate=10.0)
    lidar_prim = stage.GetPrimAtPath(lidar.paths[0])
    lidar_prim.GetAttribute("omni:sensor:Core:nearRangeM").Set(0.06)
    lidar_prim.GetAttribute("omni:sensor:Core:farRangeM").Set(10.0)
    imu = IMUSensor(IMU.create(imu_frame + "/IMU", translations=[[0, 0, 0]]))
    keys = og.Controller.Keys
    og.Controller.edit({"graph_path": "/ClockGraph", "evaluator_name": "execution"}, {
        keys.CREATE_NODES: [
            ("Tick", "omni.graph.action.OnPlaybackTick"),
            ("SimTime", "isaacsim.core.nodes.IsaacReadSimulationTime"),
            ("Clock", "isaacsim.ros2.bridge.ROS2PublishClock")],
        keys.CONNECT: [
            ("Tick.outputs:tick", "Clock.inputs:execIn"),
            ("SimTime.outputs:simulationTime", "Clock.inputs:timeStamp")],
        keys.SET_VALUES: [("Clock.inputs:topicName", "/clock")],
    })
    if not args.no_camera:
        graph, _, _, _ = og.Controller.edit(
            {"graph_path": "/CameraGraph", "evaluator_name": "push",
             "pipeline_stage": og.GraphPipelineStage.GRAPH_PIPELINE_STAGE_ONDEMAND}, {
                keys.CREATE_NODES: [
                    ("Tick", "omni.graph.action.OnTick"),
                    ("Product", "isaacsim.core.nodes.IsaacCreateRenderProduct"),
                    ("RGB", "isaacsim.ros2.bridge.ROS2CameraHelper"),
                    ("Info", "isaacsim.ros2.bridge.ROS2CameraInfoHelper")],
                keys.CONNECT: [
                    ("Tick.outputs:tick", "Product.inputs:execIn"),
                    ("Product.outputs:execOut", "RGB.inputs:execIn"),
                    ("Product.outputs:execOut", "Info.inputs:execIn"),
                    ("Product.outputs:renderProductPath", "RGB.inputs:renderProductPath"),
                    ("Product.outputs:renderProductPath", "Info.inputs:renderProductPath")],
                keys.SET_VALUES: [
                    ("Product.inputs:cameraPrim", [usdrt.Sdf.Path(camera_path)]),
                    ("Product.inputs:width", 320), ("Product.inputs:height", 180),
                    ("RGB.inputs:frameId", "camera_optical_frame"),
                    ("RGB.inputs:topicName", "/camera/image_raw"),
                    ("RGB.inputs:type", "rgb"),
                    ("Info.inputs:frameId", "camera_optical_frame"),
                    ("Info.inputs:topicName", "/camera/camera_info")],
            })
        og.Controller.evaluate_sync(graph)
        overview_graph, _, _, _ = og.Controller.edit(
            {"graph_path": "/OverviewGraph", "evaluator_name": "push",
             "pipeline_stage": og.GraphPipelineStage.GRAPH_PIPELINE_STAGE_ONDEMAND}, {
                keys.CREATE_NODES: [
                    ("Tick", "omni.graph.action.OnTick"),
                    ("Product", "isaacsim.core.nodes.IsaacCreateRenderProduct"),
                    ("RGB", "isaacsim.ros2.bridge.ROS2CameraHelper")],
                keys.CONNECT: [
                    ("Tick.outputs:tick", "Product.inputs:execIn"),
                    ("Product.outputs:execOut", "RGB.inputs:execIn"),
                    ("Product.outputs:renderProductPath", "RGB.inputs:renderProductPath")],
                keys.SET_VALUES: [
                    ("Product.inputs:cameraPrim", [usdrt.Sdf.Path("/World/OverviewCamera")]),
                    ("Product.inputs:width", 480), ("Product.inputs:height", 270),
                    ("RGB.inputs:frameId", "world"),
                    ("RGB.inputs:topicName", "/isaac/overview"),
                    ("RGB.inputs:type", "rgb")],
            })
        og.Controller.evaluate_sync(overview_graph)
    SimulationManager.setup_simulation(dt=1.0 / 60.0, device="cpu")
    SimulationManager.get_physics_scenes()[0].set_enabled_gpu_dynamics(False)
    laser_sensor = LidarSensor(lidar, annotators=[])
    meta = laser_metadata(lidar_prim)
    laser_sensor.attach_writer("RtxLidarROS2PublishLaserScan", topicName="isaac/scan_raw",
                               frameId="laser_link", **meta)
    import rclpy
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from geometry_msgs.msg import PoseStamped, TwistStamped
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import Imu, JointState, LaserScan
    from std_msgs.msg import Bool
    rclpy.init()
    node = rclpy.create_node("smartdrive_isaac_backend")
    imu_pub = node.create_publisher(Imu, "/imu/data", 10)
    odom_pub = node.create_publisher(Odometry, "/odometry/wheel", 10)
    joints_pub = node.create_publisher(JointState, "/joint_states", 10)
    truth_pub = node.create_publisher(PoseStamped, "/isaac/ground_truth", 10)
    scan_qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
    scan_pub = node.create_publisher(LaserScan, "/scan", scan_qos)
    scan_count = [0]
    commands = [0.0, 0.0]
    command_time = [0.0]
    command_count = [0]
    scan_disabled = [False]

    def accept_command(message):
        linear = float(message.twist.linear.x)
        angular = float(message.twist.angular.z)
        if not math.isfinite(linear) or not math.isfinite(angular):
            return
        linear = max(-0.4, min(0.4, linear))
        angular = max(-0.9, min(0.9, angular))
        commands[:] = [linear, angular]
        command_time[0] = time.monotonic()
        command_count[0] += 1

    cmd_sub = node.create_subscription(TwistStamped, "/isaac/cmd_vel",
                                       accept_command, 10)
    dropout_sub = node.create_subscription(
        Bool, "/isaac/control/drop_scan",
        lambda message: scan_disabled.__setitem__(0, bool(message.data)), 10)

    def crop_scan(raw):
        if (scan_disabled[0] or (args.scan_cutoff_s >= 0 and
                SimulationManager.get_simulation_time() >= args.scan_cutoff_s)):
            return
        target = LaserScan()
        target.header = raw.header
        target.angle_min = -3 * math.pi / 4
        target.angle_max = 3 * math.pi / 4
        target.angle_increment = (target.angle_max - target.angle_min) / 1080
        target.scan_time = raw.scan_time
        target.time_increment = raw.scan_time / 1081
        target.range_min = 0.06
        target.range_max = 10.0
        sampled = []
        for index in range(1081):
            angle = target.angle_min + index * target.angle_increment
            source = round((angle - raw.angle_min) / raw.angle_increment)
            if 0 <= source < len(raw.ranges):
                distance = float(raw.ranges[source])
                sampled.append(distance if target.range_min <= distance <= target.range_max
                               else math.inf)
            else:
                sampled.append(math.inf)
        target.ranges = sampled
        scan_pub.publish(target)
        scan_count[0] += 1

    scan_sub = node.create_subscription(LaserScan, "/isaac/scan_raw",
                                        crop_scan, scan_qos)
    app_utils.play()
    app_utils.update_app(steps=10)
    all_joints = ["left_wheel_joint", "right_wheel_joint", "front_caster_swivel_joint",
                  "front_support_wheel_joint", "rear_caster_swivel_joint",
                  "rear_support_wheel_joint"]
    all_indices = robot.get_dof_indices(all_joints).numpy().tolist()
    wheel_indices = all_indices[:2]
    initial = robot.get_dof_positions(dof_indices=wheel_indices).numpy()[0]
    previous_wheel = [float(initial[0]), float(initial[1])]
    odom_x = odom_y = odom_yaw = 0.0
    deadline = time.monotonic() + args.seconds
    frames = imu_count = odom_count = 0
    print(f"BACKEND_READY cmd=/isaac/cmd_vel odom=/odometry/wheel"
          f" lidar={lidar.paths[0]} imu={imu_frame} camera={not args.no_camera}"
          f" scan_fov={meta['horizontalFov']}", flush=True)
    while time.monotonic() < deadline and simulation_app.is_running():
        if time.monotonic() - command_time[0] > 0.30:
            target_linear = target_angular = 0.0
        else:
            target_linear, target_angular = commands
        wheel_target = controller.forward([target_linear, target_angular])
        max_rad_s = 80.0 * 2.0 * math.pi / 60.0
        peak = max(abs(float(value)) for value in wheel_target)
        if peak > max_rad_s:
            wheel_target *= max_rad_s / peak
        robot.apply_wheel_actions(wheel_target)
        simulation_app.update()
        for _ in range(5):
            rclpy.spin_once(node, timeout_sec=0.0)
        frames += 1
        if frames % 2 == 0:
            sim_time = SimulationManager.get_simulation_time()
            stamp_s = int(sim_time)
            stamp_ns = int((sim_time - stamp_s) * 1e9)
            wheel_positions = robot.get_dof_positions(
                dof_indices=wheel_indices).numpy()[0]
            wheel_velocities = robot.get_dof_velocities(
                dof_indices=wheel_indices).numpy()[0]
            left, right = (float(wheel_positions[0]), float(wheel_positions[1]))
            dl = (left - previous_wheel[0]) * 0.08
            dr = (right - previous_wheel[1]) * 0.08
            previous_wheel[:] = [left, right]
            step_yaw = (dr - dl) / 0.52
            step_distance = (dl + dr) / 2.0
            odom_x += step_distance * math.cos(odom_yaw + step_yaw / 2.0)
            odom_y += step_distance * math.sin(odom_yaw + step_yaw / 2.0)
            odom_yaw += step_yaw
            odom = Odometry()
            odom.header.frame_id = "odom"
            odom.child_frame_id = "base_link"
            odom.header.stamp.sec, odom.header.stamp.nanosec = stamp_s, stamp_ns
            odom.pose.pose.position.x, odom.pose.pose.position.y = odom_x, odom_y
            odom.pose.pose.orientation.z = math.sin(odom_yaw / 2.0)
            odom.pose.pose.orientation.w = math.cos(odom_yaw / 2.0)
            odom.twist.twist.linear.x = (float(wheel_velocities[0]) +
                                        float(wheel_velocities[1])) * 0.04
            odom.twist.twist.angular.z = (float(wheel_velocities[1]) -
                                          float(wheel_velocities[0])) * 0.08 / 0.52
            odom.pose.covariance[0] = odom.pose.covariance[7] = 0.01
            odom.pose.covariance[35] = 0.02
            odom.twist.covariance[0] = 0.01
            odom.twist.covariance[35] = 0.02
            odom_pub.publish(odom)
            odom_count += 1
            joints = JointState()
            joints.header.stamp = odom.header.stamp
            joints.name = all_joints
            joints.position = [float(value) for value in robot.get_dof_positions(
                dof_indices=all_indices).numpy()[0]]
            joints.velocity = [float(value) for value in robot.get_dof_velocities(
                dof_indices=all_indices).numpy()[0]]
            joints_pub.publish(joints)
            if frames % 10 == 0:
                position, orientation = robot.get_world_poses()
                truth = PoseStamped()
                truth.header.stamp = odom.header.stamp
                truth.header.frame_id = "world"
                truth.pose.position.x, truth.pose.position.y, truth.pose.position.z = map(
                    float, position.numpy()[0])
                q = orientation.numpy()[0]
                truth.pose.orientation.w, truth.pose.orientation.x = float(q[0]), float(q[1])
                truth.pose.orientation.y, truth.pose.orientation.z = float(q[2]), float(q[3])
                truth_pub.publish(truth)
        if frames % 3 == 0:
            reading = imu.get_data()
            msg = Imu()
            msg.header.frame_id = "imu_link"
            stamp = float(reading["time"])
            msg.header.stamp.sec = int(stamp)
            msg.header.stamp.nanosec = int((stamp - int(stamp)) * 1e9)
            msg.angular_velocity.x, msg.angular_velocity.y, msg.angular_velocity.z = map(
                float, reading["angular_velocity"])
            msg.linear_acceleration.x, msg.linear_acceleration.y, msg.linear_acceleration.z = map(
                float, reading["linear_acceleration"])
            orientation = reading["orientation"]
            msg.orientation.w, msg.orientation.x, msg.orientation.y, msg.orientation.z = map(
                float, orientation)
            imu_pub.publish(msg)
            imu_count += 1
    print(f"BACKEND_DONE frames={frames} commands={command_count[0]}"
          f" wheel_odom={odom_count} imu={imu_count} scans={scan_count[0]}"
          f" final_wheel_pose=({odom_x:.3f},{odom_y:.3f},{odom_yaw:.3f})", flush=True)
    app_utils.stop()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
