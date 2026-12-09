# SmartDrive

SmartDrive is an educational differential drive autonomous mobile robot (AMR) project for ROS 2 Jazzy and Gazebo Harmonic. Milestone 2 adds keyboard driving, simulated wheel feedback, and wheel odometry. The model has a 600 × 400 × 160 mm chassis, two drive wheels, a rear support ball, and a simulated mass of 22.65 kg.

## Embedded C motor control lab

Milestone 2B adds a standalone C11 laboratory for two simulated motors. The portable controller lives in `firmware/core`. The host program runs six experiments with a first-order motor model and writes CSV telemetry. It builds with GCC and CMake and has no ROS or Gazebo runtime dependency. Plotting uses Python 3 and Matplotlib 3.6 or later.

```bash
cmake -S firmware -B build/embedded-lab -DCMAKE_C_COMPILER=gcc -DCMAKE_BUILD_TYPE=Release
cmake --build build/embedded-lab
ctest --test-dir build/embedded-lab --output-on-failure
mkdir -p build/embedded-lab/telemetry
build/embedded-lab/smartdrive_lab build/embedded-lab/telemetry
MPLBACKEND=Agg python3 firmware/host_lab/plot_telemetry.py \
  build/embedded-lab/telemetry build/embedded-lab/figures
```

Use a separate build directory with `-DSMARTDRIVE_SANITIZERS=ON` for AddressSanitizer and UndefinedBehaviorSanitizer, or configure `-DSMARTDRIVE_HOST_LAB=OFF` to build just the core. CTest stores raw logs in the build directory under `Testing/Temporary`. Plots share a time axis for speed and signed PWM. [Learning guide and plots (Turkish)](docs/learning/milestone-02b-embedded-control.md)

## STM32 firmware for NUCLEO-C031C6

Milestone 2C builds two Cortex-M0+ ELF profiles from the same C11 motor core. The board profile configures quadrature timers and an independent watchdog. The Wokwi profile uses synthetic encoder feedback and exposes PWM, direction, enable, and a timer marker to a logic analyzer.

Build with Python 3, an existing STM32CubeC0 SDK, and ARM GCC. The script accepts the Windows CubeIDE compiler from WSL. Point these variables at your existing installation.

```bash
stm32_sdk=/path/to/STM32Cube_FW_C0_V1.4.1
stm32_gcc=/path/to/arm-none-eabi-gcc
python3 firmware/stm32/build.py --sdk "$stm32_sdk" --gcc "$stm32_gcc" --profile board
python3 firmware/stm32/build.py --sdk "$stm32_sdk" --gcc "$stm32_gcc" --profile wokwi
```

Outputs are in `build/stm32/board` and `build/stm32/wokwi`. `STATUS` reports motor and control-loop telemetry over USART2. `TIMING` reports which timing guards tripped. `ENABLE` arms the controller, `RPM 25 -25` sets signed targets, and `DISABLE` closes both gates. After a fault, run `RESET` and `ENABLE` before sending a new target.

Start a fresh session with **Wokwi: Start Simulator** from the repository root. The extension listens on RFC2217 port 4000. The validation tools use PySerial and Matplotlib. On Ubuntu 24.04 they are available as `python3-serial` and `python3-matplotlib`.

```bash
capture=build/stm32/validation/local
python3 firmware/stm32/wokwi_uart_test.py --short-capture --output "$capture"
```

Press the simulator's **Stop** button to export the logic analyzer data, then run the measurement and plot tools.

```bash
python3 firmware/stm32/wokwi_vcd.py build/stm32/wokwi/smartdrive.vcd --output "$capture"
python3 firmware/stm32/plot_wokwi.py "$capture"
```

Run the UART tool without `--short-capture` for the 8-second traffic phase. The simulator validates the synthetic encoder profile, UART, and virtual GPIO timing. The board profile needs physical tests for the quadrature inputs, IWDG, and motor driver. The Wokwi CLI smoke scenario requires `WOKWI_CLI_TOKEN`.

[Pin assignments and validation guide (Turkish)](docs/learning/milestone-02c-stm32.md) · [Recorded results](PROGRESS.md#milestone-2c--stm32-embedded-firmware)

## Milestone 3A · Mechanical and electronic design

The 3A prototype uses the existing 160 mm wheels, 420 mm track and STM32 timing limits. The sizing model covers wheel RPM, load transfer, torque, traction, electrical power, payload and battery runtime. Component data, model assumptions and open physical acceptance checks are recorded in the design guide.

```bash
python3 engineering/mechatronics/calculator.py --output build/mechatronics/calculations
python3 -m unittest discover -s engineering/mechatronics/tests -v
```

The calculator uses Python 3.11+ with no additional Python packages. Edit `engineering/mechatronics/design.toml` and `scenarios.toml` to change assumptions. The design directory holds the editable OpenSCAD assembly, Graphviz sources, wiring table, BOM and FMEA.

[Design, commissioning and learning guide (Turkish)](docs/learning/milestone-03a-mechatronics.md) · [Design results](PROGRESS.md#milestone-3a--mechanical--electronic-system-design)

## ROS 2 and Gazebo setup

Use Ubuntu 24.04 or WSL2 with ROS 2 Jazzy, Gazebo Harmonic, and RViz 2. A clean clone has no `build/m2` directory or local dependency overlay. Install the missing Jazzy packages explicitly before running the motion simulation.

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

In this default simulation, the drive controller publishes `odom → base_link`. The robot state publisher provides the remaining robot transforms. The drive configuration limits longitudinal speed to ±0.5 m/s and yaw rate to ±1.0 rad/s. It applies acceleration and braking settings in both directions. The Xacro model and controller share the same 0.080 m wheel radius and 0.420 m track width.

- [smartdrive_description](src/smartdrive_description) contains the robot model, shared wheel geometry, and RViz views.
- [smartdrive_control](src/smartdrive_control) configures the Gazebo wheel interfaces and the controllers.
- [smartdrive_simulation](src/smartdrive_simulation) brings up the world and the control stack.
- [Milestone 2 learning guide (Turkish)](docs/learning/milestone-02-motion-control.md) explains the motion pipeline and includes three exercises.
- [Progress and measurements (Turkish)](PROGRESS.md) records validation results and known limitations.

## Milestone 3B · LiDAR, IMU and sensor fusion

The sensor launch adds a 10 Hz planar LiDAR on `/scan` (`laser_link`) and a 50 Hz IMU on `/imu/data` (`imu_link`). Wheel odometry stays available on `/odometry/wheel`. The 50 Hz EKF publishes `/odometry/filtered` and `odom → base_link`. Gazebo reference odometry is enabled explicitly for evaluation.

```bash
sudo apt install ros-jazzy-robot-localization ros-jazzy-rviz-imu-plugin python3-matplotlib
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch smartdrive_simulation sensor_fusion.launch.py headless:=true rviz:=true
```

Use `LIBGL_ALWAYS_SOFTWARE=1` for Mesa software rendering where available. Start the validation runs in a fresh session with the sourced workspace and no other test process on the selected ROS domain.

```bash
python3 -m unittest discover -s tests/sensor_fusion -v
for profile in nominal noise_bias faults slip; do
  bash tools/sensor_fusion/run_headless.sh "$profile" "build/sensor-fusion/$profile"
  python3 tools/sensor_fusion/plot_comparison.py "build/sensor-fusion/$profile"
done
```

Each run writes raw, filtered and reference CSV data, a PASS/FAIL report and a comparison plot under `build/sensor-fusion/`. The learning guide describes the data flow, covariance choices, metrics and hardware validation still open. [Sensor fusion guide and RViz capture (Turkish)](docs/learning/milestone-03b-sensor-fusion.md) · [Measured results](PROGRESS.md#milestone-3b--lidar-imu-ve-sensör-füzyonu)

## Milestone 4 · SLAM, localization and autonomous navigation

The `smartdrive_navigation` package starts a Gazebo factory with SLAM Toolbox
for mapping, or AMCL and Nav2 for navigation with a saved map. Both modes reuse
the simulated LiDAR, IMU, and EKF from 3B. Install the additional Jazzy packages
after completing the ROS and sensor-fusion setup above.

```bash
sudo apt install ros-jazzy-slam-toolbox ros-jazzy-navigation2 ros-jazzy-nav2-bringup
colcon build --symlink-install --base-paths src
source install/setup.bash
ros2 launch smartdrive_navigation factory.launch.py mode:=mapping rviz:=true
```

Follow the [Turkish navigation guide](docs/learning/milestone-04-navigation.md)
to drive the mapping route, save the map, set an initial pose and select an RViz
goal. The guide also documents the RevF1 footprint override and the tests.

```bash
python3 -m unittest discover -s tests/navigation -v
bash tools/navigation/run_headless.sh build/navigation/validation
```

### STM32 hardware backend (Milestone 4D)

The RevF1 physical backend uses a C++17 `ros2_control` `SystemInterface`, a
versioned CRC UART protocol, encoder feedback, watchdogs, latched faults and
ROS diagnostics. Gazebo remains a separate backend. A real LiDAR and IMU
publisher must be provided for physical SLAM/Nav2 use.

```bash
ros2 launch smartdrive_navigation factory.launch.py backend:=stm32 robot_variant:=revf1 mode:=navigation serial_port:=/dev/ttyACM0 map:=/absolute/path/factory.yaml
```

See the [Turkish hardware integration guide](docs/learning/milestone-04d-hardware.md)
and [test report](docs/learning/results/hardware/report.md) for firmware builds,
calibration assumptions, emulator tests and unverified physical checks.

## Milestone 5 · Isaac Sim digital twin

The RevF1 USD factory and isolated Isaac Sim ROS 2 backend are in
[`assets/isaac`](assets/isaac) and [`tools/isaac`](tools/isaac). The backend
connects to the existing Jazzy EKF, SLAM Toolbox, AMCL and Nav2 nodes through
the Isaac Sim ROS 2 Bridge. Its motion command topic is `/isaac/cmd_vel`;
the STM32 interface is not started by `backend:=isaac`.

See the [Turkish setup and technical guide](docs/learning/milestone-05-isaac-sim.md)
and [measured test report](docs/learning/results/isaac/report.md) for Windows/WSL
commands, screenshots, performance and outstanding verification. The local RTX
5060 Laptop GPU has 8151 MiB VRAM, below Isaac Sim 6.2's published minimum.

### Milestone 5B reliability validation

For 8 GB GPUs, run navigation with `-NoCamera`; `-MotionBVH` enables moving
object support for the RTX LiDAR and must be measured separately. The backend
records FPS, simulated time / wall time, GPU use and VRAM in a JSON report.
The revised map driver uses simulation time for each waypoint and a wall time
limit if the simulator stalls. The test tools record ten individual Nav2
missions, moving obstacle detection and replanning, actual robot speed after
cancel or scan loss, PhysX wheel contacts, and virtual low obstacle protection.
Isaac navigation uses Smac 2D after a measured Navfn `NO_VALID_PATH` failure;
Gazebo and STM32 retain their existing planner settings.
The live Motion BVH cart run passed the LiDAR, costmap, replanning and goal
checks; the strict four-wheel PhysX contact check still fails at the front
caster, and the ten-mission series retains its first timeout.
Missing checks or exceptions make a report fail. See the [Turkish 5B guide](docs/learning/milestone-05-isaac-sim.md#milestone-5b-güvenilirlik-ve-kabul-ölçümleri)
and [5B measured results](docs/learning/results/isaac/5b/report.md).
The Isaac, Gazebo and STM32 backends remain separate; no physical card test is
claimed.

### Milestone 6 Mission Control

The single-robot RevF1 Mission Control runs an ASP.NET Core/EF Core API with
PostgreSQL, a React/TypeScript operator panel and a Python ROS 2 gateway. Tasks
are queued by priority, navigate via Nav2, pause for operator load/unload
confirmation, and record outcomes and durations. SignalR updates the live
dashboard from real ROS map, pose, route, speed and diagnostics. Reconnects and
process restarts require explicit operator re-arm; the dashboard cannot send
motor commands. The STM32 backend is excluded from simulation mission dispatch.
See the [setup guide](mission-control/README.md), [Turkish architecture and
education](docs/learning/milestone-06-mission-control.md), [test report](docs/learning/results/mission-control/report.md),
and [desktop](docs/learning/figures/mission-control/dashboard-desktop.png) /
[mobile](docs/learning/figures/mission-control/dashboard-mobile.png) captures.
Milestone 5B's failed long-run series, front caster contact gap and intermittent
Gazebo issue remain open; no physical STM32 validation is claimed.
