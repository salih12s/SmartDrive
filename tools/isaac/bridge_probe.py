"""Probe Isaac Sim 6.2 ROS 2 Bridge /clock visibility from Windows to WSL."""
import argparse
import time

from isaacsim import SimulationApp

simulation_app = SimulationApp({"headless": True, "width": 640, "height": 360,
                                "multi_gpu": False})

import isaacsim.core.experimental.utils.app as app_utils
import omni.graph.core as og
from isaacsim.core.experimental.utils import stage as stage_utils
from isaacsim.core.simulation_manager import SimulationManager


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--seconds", type=float, default=30.0)
    args = parser.parse_args()
    app_utils.enable_extension("isaacsim.ros2.bridge")
    simulation_app.update()
    opened, stage = stage_utils.open_stage(args.scene)
    if not opened or not stage:
        raise RuntimeError("Stage open failed")
    og.Controller.edit({"graph_path": "/ClockGraph", "evaluator_name": "execution"}, {
        og.Controller.Keys.CREATE_NODES: [
            ("Tick", "omni.graph.action.OnPlaybackTick"),
            ("SimTime", "isaacsim.core.nodes.IsaacReadSimulationTime"),
            ("Clock", "isaacsim.ros2.bridge.ROS2PublishClock"),
        ],
        og.Controller.Keys.CONNECT: [
            ("Tick.outputs:tick", "Clock.inputs:execIn"),
            ("SimTime.outputs:simulationTime", "Clock.inputs:timeStamp"),
        ],
        og.Controller.Keys.SET_VALUES: [("Clock.inputs:topicName", "/clock")],
    })
    SimulationManager.setup_simulation(dt=1.0 / 60.0, device="cpu")
    SimulationManager.get_physics_scenes()[0].set_enabled_gpu_dynamics(False)
    import rclpy
    from rosgraph_msgs.msg import Clock
    rclpy.init()
    probe = rclpy.create_node("smartdrive_isaac_clock_probe")
    samples = []
    subscription = probe.create_subscription(
        Clock, "/clock", lambda msg: samples.append(
            msg.clock.sec + msg.clock.nanosec * 1e-9), 10)
    app_utils.play()
    deadline = time.monotonic() + args.seconds
    frames = 0
    print("BRIDGE_READY clock=/clock", flush=True)
    while time.monotonic() < deadline and simulation_app.is_running():
        simulation_app.update()
        rclpy.spin_once(probe, timeout_sec=0.0)
        frames += 1
    print(f"BRIDGE_FRAMES frames={frames} local_clock_samples={len(samples)}"
          f" last_time={samples[-1] if samples else None}", flush=True)
    probe.destroy_node()
    rclpy.shutdown()
    app_utils.stop()


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
