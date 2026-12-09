# SmartDrive V1 · RevF1 AMR Digital Twin

SmartDrive is a reproducible **simulation prototype** of a differential drive autonomous mobile robot. A CAD derived RevF1 model runs in ROS 2 Jazzy and Gazebo Harmonic; a separate NVIDIA Isaac Sim backend reuses the EKF, SLAM, AMCL and Nav2 stack. A single robot Mission Control application assigns transport jobs, waits for operator load/unload confirmation and records results in PostgreSQL. STM32 firmware and a `ros2_control` hardware interface are included for laboratory integration. **Physical robot operation has not been validated.**

![RevF1 model in RViz](docs/learning/results/revf1/rviz-model.png)

| Gazebo RevF1 navigation | Isaac Sim factory |
|---|---|
| ![Gazebo RevF1 navigation](docs/learning/results/revf1/gazebo-navigation.png) | ![Isaac Sim factory](docs/learning/results/isaac/overview.png) |

![Live Gazebo transport in the Mission Control operations workspace](docs/learning/figures/v1-release/premium-dashboard/desktop-1440.png)

[Wide workspace](docs/learning/figures/v1-release/premium-dashboard/desktop-1920.png) · [Full screen factory](docs/learning/figures/v1-release/premium-dashboard/factory-fullscreen.png) · [RevF1 CAD close-up](docs/learning/figures/v1-release/premium-dashboard/robot-closeup.png) · [Mobile](docs/learning/figures/v1-release/premium-dashboard/mobile.png)

Mission Control combines a factory viewport, a tabbed robot and mission inspector, and an expandable operations log. The browser loads a GLB assembled from the RevF1 CAD meshes. Static layouts are generated from Gazebo SDF and Isaac USDA, while AMCL pose, station coordinates, mission state and Nav2 paths come from live telemetry.

[Isaac Sim RTX showcase](docs/learning/figures/v1-release/closure/factory.png) · [RevF1 CAD close-up](docs/learning/figures/v1-release/closure/isometric.png) · [Real Isaac Mission Control run](docs/learning/figures/v1-release/closure/isaac-mission.png) · [LiDAR sample](docs/learning/figures/v1-release/closure/lidar.png)

## V1 scope and technology

| Layer | Implementation |
|---|---|
| Mechanical | RevF1 STEP source, optimized OBJ visuals, simplified collisions and independently jointed drive/support wheels. CAD envelope **652 × 555 × 419 mm**; Ø160 × 35 mm drive wheels, 520 mm track, Ø50 mm front/rear supports. Mass and inertia are documented estimates pending physical measurement. |
| Electronics and firmware | NUCLEO-C031C6 laboratory target; C11 PID, encoder, UART CRC/session protocol, heartbeat, watchdog and latched faults. Motor, H-bridge, battery and encoder choices are engineering candidates. |
| Robot software | ROS 2 Jazzy, `ros2_control`, `diff_drive_controller`, `robot_localization` EKF, SLAM Toolbox, AMCL, Nav2, TF2 and RViz. RevF1 wheel radius **0.080 m**; track **0.520 m**. |
| Simulators | Gazebo Harmonic is the main integrated test environment. Isaac Sim 6.2 has a separate PhysX/RTX ROS 2 backend and USD factory. |
| Mission Control | ASP.NET Core 10 Web API, EF Core, PostgreSQL, React/TypeScript, SignalR, Three.js/React Three Fiber visual scene and an `rclpy` Nav2 ActionClient gateway. One robot, priority queue, operator confirmations, history and reconnect protection. |

The operator panel never publishes `cmd_vel`, wheel RPM or UART commands. Mission Control rejects STM32 dispatch, and simulation backends use separate ROS domains. Software stopping and fault latching are **not certified emergency stop systems**.

## System architecture

```mermaid
flowchart LR
  CAD[RevF1 STEP / meshes / URDF] --> SIM[Gazebo or Isaac Sim]
  SIM -->|LiDAR, IMU, wheel odometry, clock| ROS[ROS 2: EKF · SLAM/AMCL · Nav2]
  ROS -->|TwistStamped, simulation only| SIM
  UI[React operator panel] <-->|HTTP + SignalR| API[ASP.NET Core Mission API]
  API <-->|EF Core| DB[(PostgreSQL)]
  API <-->|goals, feedback, telemetry| GW[rclpy Mission Gateway]
  GW <-->|NavigateToPose action| ROS
  HW[STM32 firmware + UART SystemInterface] -. separate physical backend .-> ROS
```

The localization chain is `map → odom → base_link`: AMCL owns `map → odom`, EKF owns `odom → base_link`, and robot state publisher owns the sensor and wheel frames. The [Turkish technical portfolio](docs/learning/v1-technical-portfolio.md) covers components, topics, TF, firmware and Mission Control data flow.

## Quick start: Gazebo + Mission Control

Prerequisites: Ubuntu 24.04 or WSL2 with ROS 2 Jazzy, Gazebo Harmonic, `colcon`, Python 3 and Docker Compose. Install the Jazzy packages used by this workspace, including `ros-jazzy-ros2-control`, `ros-jazzy-pal-statistics`, `ros-jazzy-pal-statistics-msgs`, `ros-jazzy-gz-ros2-control`, `ros-jazzy-diff-drive-controller`, `ros-jazzy-joint-state-broadcaster`, `ros-jazzy-robot-localization`, `ros-jazzy-slam-toolbox`, `ros-jazzy-navigation2` and `ros-jazzy-nav2-bringup`. In WSL, enable Docker Desktop integration or run Compose in Windows. See the [platform setup guide](mission-control/README.md) and [clean installation](docs/learning/v1-clean-install.md).

From the repository root:

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --base-paths src
python3 mission-control/scripts/init_env.py --backend gazebo
docker compose --env-file mission-control/.env -f mission-control/compose.yaml up -d --build
```

In two further terminals, from the repository root:

```bash
# Terminal 1: Gazebo RevF1, saved map and Nav2
source mission-control/scripts/ros_env.sh
ros2 launch smartdrive_navigation factory.launch.py \
  backend:=gazebo robot_variant:=revf1 mode:=navigation \
  map:="$PWD/src/smartdrive_navigation/maps/factory.yaml" rviz:=false headless:=true
```

```bash
# Terminal 2: ROS 2 Mission Gateway
source mission-control/scripts/ros_env.sh
set -a; source mission-control/.env; set +a
export MISSION_API_URL=http://127.0.0.1:8080 SMARTDRIVE_HARDWARE_DOMAIN_ID=0
python3 mission-control/gateway/mission_gateway.py
```

Open `http://127.0.0.1:3000` and sign in with the locally generated `MISSION_OPERATOR_KEY`. Select **Robotu etkinleştir**, create a pickup/dropoff job, then confirm load and unload. Credentials stay in the ignored `mission-control/.env`. The database uses a named Compose volume, so normal container restarts retain history. For mapping, use `mode:=mapping` and the [navigation guide](docs/learning/milestone-04-navigation.md).

The desktop panel starts in **3B**. Use **2B** to open the ROS occupancy grid and the expand button for full screen 3D. Camera controls include isometric, top, free and robot tracking. Selecting the robot opens telemetry. Mobile starts with 2D. The [dashboard validation report](docs/learning/results/v1-release/premium-dashboard/report.md) records the browser and Gazebo results, performance measurements and model generation commands.

Isaac Sim requires its installed Windows application, a separate ROS domain, Fast DDS peer profile, separate Compose project/database and the [Isaac run guide](docs/learning/milestone-05-isaac-sim.md). Never point an Isaac gateway at the Gazebo database. STM32 integration and commissioning gaps are in the [hardware guide](docs/learning/milestone-04d-hardware.md).

## Measured evidence

| Test environment | Result | Record |
|---|---|---|
| Fresh native firmware CMake/CTest, Release | **17/17 passed**; the earlier 16/16 used a stale build tree without the `protocol` test | [V1 report](docs/learning/results/v1-release/report.md) |
| Real Gazebo RevF1 + Nav2 + Mission Control | **3/3** Milestone 6 jobs and **two** additional V1 single task demos passed | [Mission Control report](docs/learning/results/mission-control/report.md), [V1 report](docs/learning/results/v1-release/report.md) |
| Gazebo cancellation, unreachable goal and API outage | Measured stop and failure/rearm behavior passed | [Safety records](docs/learning/results/mission-control/report.md) |
| Isaac Sim Motion BVH moving obstacle | **5/5** functional checks in one run | [Milestone 5B report](docs/learning/results/isaac/5b/report.md) |
| Isaac Sim long navigation series | **10 successes in 11 attempts; series failed** because one timed out | [Milestone 5B report](docs/learning/results/isaac/5b/report.md) |
| Closure Isaac Sim + Mission Control | **1/1** controlled transport on the low-obstacle map after two failed attempts | [Closure report](docs/learning/results/v1-release/closure/report.md) |
| Independent Jazzy build | **5 packages built** in the official ROS container. Native WSL stopped at missing `hardware_interface`. | [Clean build record](docs/learning/results/v1-release/closure/ros-container.log) |
| Physical STM32/robot | **Not tested** | [Hardware report](docs/learning/results/hardware/report.md) |
| 3D Mission Control + real Gazebo transport | **3/3** additional end-to-end tasks passed; live scene/API pose, heading, route and target browser checks **10/10** | [Visual polish report](docs/learning/results/v1-release/visual-polish/report.md) |

Raw JSON, failed runs and the controlled Isaac Mission Control attempt are in the [V1 release candidate report](docs/learning/results/v1-release/report.md). Simulation measurements are not physical performance claims.

## Repository map

```text
engineering/revf1/          STEP source, CAD measurements and mesh export
engineering/mechatronics/   candidate electronics, sizing, BOM and FMEA
firmware/core, firmware/stm32/  portable control and STM32 board firmware
src/smartdrive_description/ URDF/Xacro and RevF1 meshes
src/smartdrive_control/     Gazebo and STM32 ros2_control backends
src/smartdrive_navigation/  SLAM, AMCL, Nav2, maps and factory launch
src/smartdrive_simulation/  Gazebo worlds, sensor bridges and EKF
assets/isaac, tools/isaac/  USD factory and isolated Isaac backend
mission-control/            API, database migration, web panel and ROS gateway
docs/learning/              Turkish guides, figures and raw test records
```

## Open engineering work

- The original Isaac LiDAR map omitted a fixed low obstacle and reproduced Nav2 `ABORTED: 105`. With the obstacle marked in a separate map, one controlled Mission Control transport completed. The first pickup approach still entered recovery once. Repeat reliability remains open.
- Isaac Sim's front support wheel does not maintain continuous PhysX contact. Its strict four point contact test failed; inertia and load distribution remain estimates.
- Gazebo has an intermittent Nav2 replanning failure; a successful regression does not close it.
- The Isaac long mission series is **10/11**, not a passing reliability series. The 8 GB RTX 5060 is below Isaac Sim 6.2's published minimum and reduces real time performance.
- Physical STM32, drivetrain, sensors, payload, battery, stop distance and safety circuitry have not been commissioned. No production, field readiness or safety certification is claimed.

Next steps are mechanical contact analysis, repeatable long mission reliability runs, Gazebo replanning root cause analysis and supervised physical commissioning. No official release tag or main branch merge is part of this candidate.
