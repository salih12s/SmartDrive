# SmartDrive

SmartDrive is an educational differential drive autonomous mobile robot (AMR) project for ROS 2 Jazzy and Gazebo Harmonic. Milestone 2 adds keyboard driving, simulated wheel feedback, and wheel odometry. The model has a 600 × 400 × 160 mm chassis, two drive wheels, a rear support ball, and a simulated mass of 22.65 kg.

## Setup

Use Ubuntu 24.04 or WSL2 with ROS 2 Jazzy, Gazebo Harmonic, and RViz 2. Install any missing control packages on your machine.

```bash
sudo apt install ros-jazzy-gz-ros2-control ros-jazzy-diff-drive-controller \
  ros-jazzy-joint-state-broadcaster ros-jazzy-ros2controlcli \
  ros-jazzy-teleop-twist-keyboard
```

```bash
cd ~/smartdrive_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

Run the following commands in separate terminals. Source `/opt/ros/jazzy/setup.bash` and `~/smartdrive_ws/install/setup.bash` in each one. When isolating a session with `ROS_DOMAIN_ID` and `GZ_PARTITION`, use the same values across its terminals.

## Run the simulation

```bash
ros2 launch smartdrive_simulation simulation.launch.py
```

Append `headless:=true` to run without the Gazebo window. The launch spawns the robot, waits for the embedded controller manager, and activates the joint state broadcaster before the drive controller. Both controllers should appear as `active`.

```bash
ros2 control list_controllers
```

Stop the launch with Ctrl+C and run the same command to restart an empty world with fresh odometry.

## Drive from the keyboard

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \
  -p stamped:=true -p use_sim_time:=true -p frame_id:=base_link \
  -p speed:=0.25 -p turn:=0.75 -r cmd_vel:=/cmd_vel
```

| Keys | Action |
| --- | --- |
| `i` / `,` | Drive forward / backward |
| `j` / `l` | Rotate left / right in place |
| `u` / `o` | Turn left / right while driving forward |
| `k` | Send zero velocity |
| `q` / `z` | Increase / decrease both speed settings |
| `w` / `x` and `e` / `c` | Adjust linear and angular settings independently |
| Ctrl+C | Send a final zero command and exit |

Start typing once the simulation is running and both controllers are active. The keyboard sends a command on each key event. OS key repeat keeps a held command fresh. The controller starts braking 0.5 simulation seconds after the last command stamp if key events or the publisher stop. Use `k` for a deliberate stop.

## Visualize odometry

```bash
rviz2 -d "$(ros2 pkg prefix --share smartdrive_description)/rviz/motion.rviz" \
  --ros-args -p use_sim_time:=true
```

The motion view uses `odom` as the fixed frame and takes joint transforms from the running simulation. For standalone model inspection, use `ros2 launch smartdrive_description display.launch.py` in a separate ROS domain or with the simulation stopped.

## Interfaces

| Topic | Type or purpose |
| --- | --- |
| `/cmd_vel` | `geometry_msgs/msg/TwistStamped`, using the Gazebo clock |
| `/drive/cmd_vel_out` | Stamped command after velocity and acceleration limits |
| `/odom` | `nav_msgs/msg/Odometry`, estimated from wheel positions |
| `/joint_states` | Wheel position and velocity reported by Gazebo |
| `/tf`, `/tf_static` | Odometry and robot transforms |
| `/clock` | Simulation time bridged from the Gazebo world |

The drive controller publishes `odom → base_link`. The robot state publisher provides the remaining robot transforms. The drive configuration limits longitudinal speed to ±0.5 m/s and yaw rate to ±1.0 rad/s. It applies acceleration and braking settings in both directions. The Xacro model and controller share the same 0.080 m wheel radius and 0.420 m track width.

- [smartdrive_description](src/smartdrive_description) contains the robot model, shared wheel geometry, and RViz views.
- [smartdrive_control](src/smartdrive_control) configures the Gazebo wheel interfaces and the controllers.
- [smartdrive_simulation](src/smartdrive_simulation) brings up the world and the control stack.
- [Milestone 2 learning guide (Turkish)](docs/learning/milestone-02-motion-control.md) explains the motion pipeline and includes three exercises.
- [Progress and measurements (Turkish)](PROGRESS.md) records validation results and known limitations.
