# SSDrive · RevF2 four-wheel transport robot

RevF2 has two front and two rear drive wheels, rounded red bodywork and a gold load deck. The **864 × 690 mm deck** is 50% longer and wider than the first RevF2 design. The 650 × 654 mm grip pad sits behind the lidar. The side panels cover the hubs, leaving the bottom 39 mm of the tires exposed. Load capacity and durability remain unverified.

[FreeCAD](engineering/revf2/SSDrive_RevF2.FCStd) · [STEP](engineering/revf2/SSDrive_RevF2.step) · [Blender](engineering/revf2/SSDrive_RevF2.blend) · [GLB](mission-control/web/public/models/revf2.glb) · [Tasarım ve Gazebo testi](engineering/revf2/README.md)

The [SSDrive S, M and L design study](engineering/ssdrive_family/README.md) sets gross load targets of 100, 500 and 1,200 kg. S builds on RevF2. M and L have separate chassis concepts. The [offline comparison](engineering/ssdrive_family/index.html) includes the three CAD models. The [Rev C mechanical review](engineering/ssdrive_family/SSDrive_RevC.pdf) adds eleven dimensioned sheets for the three variants. The [interactive Rev B assembly](engineering/ssdrive_family/m04/viewer.html) shows the internal layout and lift travel. The [M pilot report](engineering/ssdrive_family/M03-M08.md) covers the simulation results, control software and preliminary drawings. Physical load ratings remain unverified.

![SSDrive RevF2 with enclosed wheels and a rounded cargo deck](docs/learning/figures/revf2/SSDrive.png)

## SmartDrive project and RevF1 compatibility

SmartDrive is a reproducible **simulation prototype** of a differential drive autonomous mobile robot. A CAD derived RevF1 model runs in ROS 2 Jazzy and Gazebo Harmonic; a separate NVIDIA Isaac Sim backend reuses the EKF, SLAM, AMCL and Nav2 stack. Mission Control assigns transport jobs to one robot and records results in PostgreSQL. V1 uses operator confirmations for loading and unloading. V2 verifies those steps in simulation. STM32 firmware and a `ros2_control` hardware interface are included for laboratory integration. **Physical robot operation has not been validated.**

## V8.0 · Interactive 3D factory

Install the web dependencies once with `(cd mission-control/web && npm ci)`. With Python 3, NumPy and OpenCV available, run `tools/v8/run.sh` and open the [factory console](http://127.0.0.1:3018/hall). Select a line in the scene, enter a quantity, choose **Görev ver** and press **Başlat**. Choose **SSDrive yakın plan** for a close-up of any of the six RevF2 robots, or switch to its front camera. The simulation runs locally without a PLC.

The 24 × 16 m hall includes two forklifts, two pedestrians, three roller conveyors, raw stock and outbound racks. Run `tools/v8/run.sh live` in a second WSL terminal to mirror the console into Isaac Sim 6.2 on Windows. The separate `tools/v8/run.sh isaac` command generates an animated USD and two RTX views. Both displays use the same kinematic model. The V5 PhysX trials remain separate.

[Turkish walkthrough](docs/learning/v8-factory.md) · [Eight-hour shift](docs/learning/results/v8/shift.json) · [Project review](docs/learning/results/v8/review.md)

![Interactive dispatch, production lines and fleet cameras](docs/learning/figures/revf2/console.png)

## V6.5 · Forecasting, energy and maintenance

Run `tools/v6/run.sh` and open [Analysis and maintenance](http://127.0.0.1:3009/production#analiz). With the simulation paused, enable **Otomatik sipariş** and select **30 dk ilerlet** twice. The first half hour trains the demand model. The second adds scored forecasts, robot energy use and machine condition trends.

Run `tools/v6/run.sh compare` to replay four policies against identical simulated orders and outages. In this scenario, energy-aware routes plus predictive maintenance used 2.19% less robot energy and reduced summed line downtime from 33 to 11 minutes. Mean order completion time rose from 112.47 to 119.06 seconds. All policies shipped 367 units by the eight-hour cutoff and 370 after another 124 seconds. The vibration signal and failure threshold are simulated.

[Turkish guide and assumptions](docs/learning/v65-optimization.md) · [Policy comparison](docs/learning/results/v65/comparison.json)

![Demand forecast, battery consumption and line condition](docs/learning/figures/v65/analysis.png)

## V6.0 · Production and warehouse simulation

Run `tools/v6/run.sh` with Python 3, NumPy and OpenCV. Open [Production](http://127.0.0.1:3009/production) and select **Başlat**. Try **Arıza ver** on one line, watch the other two keep working, then select **Onar**. Enable **Otomatik sipariş** for continuing demand.

Three robots share one discrete-event simulation with material shelves, conveyors, machines, finished goods, a forklift and a pedestrian. The fleet planner reserves the crossings as well as the robot routes. Production and the original fleet exercise save separate sessions. The Gazebo and Isaac Sim experiments remain independent.

The eight-hour scenario received 238 orders for 370 units. It shipped 367 by the cutoff and the final three within 124 additional simulated seconds. Two machine outages and eight rejected parts were included.

[Turkish operator guide](docs/learning/v6-production.md) · [Reproducible shift report](docs/learning/results/v6/shift.json)

![SmartDrive production floor, stocks and orders](docs/learning/figures/v6/production.png)

## V5.0 · Simulation digital twin

Run `tools/v5/run.sh` with Python, NumPy and OpenCV. Open [Digital Twin](http://127.0.0.1:3009/twin) to scrub the included recordings. The dashboard works without ROS, a GPU or a physical robot. For live data, start a simulation in another terminal and select **Canlı izle**.

Three articulated RevF1 robots each lifted a free 80 g cube, drove 1.5 m and released it in a shared Isaac Sim scene. The largest measured placement error was 3.14 mm. Separate Gazebo runs tested a neural RGB-D part classifier in two consecutive deliveries and checked Nav2 recovery from sensor loss. The ROS 2 STM32 driver passed 14 checks against a software serial emulator. These experiments use independent clocks and the twin has read-only access.

[Setup and results in Turkish](docs/learning/v5-twin.md) · [PhysX](docs/learning/results/v5/transfer.json) · [Gazebo](docs/learning/results/v5/factory.json) · [Virtual motors](docs/learning/results/v5/motors.json)

![Three simultaneous payload transfers in the digital twin](docs/learning/figures/v5/twin.png)

## V4.0 · Three-robot fleet

Start `python3 mission-control/fleet/server.py` with NumPy and OpenCV installed and open [Mission Control](http://127.0.0.1:3009). Queue transfers from A/B/C to X/Y/Z. Try a wrong part or close the central aisle before starting. The local Python and SQLite simulator reserves time slots for pickup, delivery and return to three dedicated charge bays.

![Three RevF1 robots with reserved routes in Mission Control V4](docs/learning/figures/v4/fleet.png)

Across ten simulated order sets, the scheduler delivered 1,200 accepted parts, rejected 60 and reduced total simulated shift time by 14.76% compared with first-available dispatch. The lane simulation, the Isaac Sim articulation test and the two Gazebo RGB-D transfers are separate experiments. The generated USD timeline replays the fleet positions and load indicators.

[Turkish setup and scope](docs/learning/v4-fleet.md) · [Scheduling comparison](docs/learning/results/v4/fleet.json) · [Isaac mechanics](docs/learning/results/v4/mechanics.json) · [Gazebo vision](docs/learning/results/v4/gazebo.json)

## V3.0 · Factory operations

Queue A/B/C transfers in Mission Control. The pickup follows the same 80 g workpiece across jobs. The robot checks its energy reserve before pickup and can visit charger D. Each simulator keeps one world running throughout the session.

| Profile | Panel | API | Simulation |
|---|---|---|---|
| `gazebo-v3` | [3007](http://127.0.0.1:3007) | 8087 | RevF1, Nav2, RGB-D, MoveIt 2 and friction grasp |
| `isaac-v3` | [3008](http://127.0.0.1:3008) | 8088 | Kinematic chassis and vacuum tool, dynamic PhysX payload, scripted traffic and A* |

The standalone Isaac Sim run completed 100 transfers, covered 455.735 m under load, recovered from three planned data interruptions and returned to D. Gazebo and the Mission Control queue have separate, shorter integration tests.

[Setup and validation in Turkish](docs/learning/v3-factory.md) · [Gazebo results](docs/learning/results/v3/gazebo.json) · [Isaac endurance audit](docs/learning/results/v3/audit.json)

![Mission Control tracking a loaded transfer in Gazebo](docs/learning/figures/v3/gazebo.png)

## V2.5 · Continuous factory simulation

Run `tools/v2/run.sh --factory` for two deliveries in one Gazebo world. RevF1 leaves D, waits for a moving cart, carries the same 80 g cube from A through the rack aisle to B, measures it again at B, delivers it to C and parks at D. The experiment uses simulated lidar and IMU, wheel odometry, EKF, AMCL, Nav2, floor markers and two RGB-D views. This local scenario is independent of the V2 and V3 Mission Control profiles.

[Factory setup, assumptions and checks](docs/learning/v2-manipulation.md#deney-6--kesintisiz-fabrika-turu) · [Factory replay screenshot](docs/learning/figures/v2-bench/factory.png)

## V2 · Autonomous pick, drive and place

Run `tools/v2/run.sh --delivery` to approach station A, read the floor marker, locate an 80 g cube by RGB-D, grasp it, drive 1.6 m with it and release it at station B. Both Nav2 legs and arm motions run in one Gazebo world. MoveIt 2 checks the arm paths. The gripper holds the free cube by friction. Run `--wrong-tag` to check that a mismatched ArUco marker keeps the arm folded (expected exit code 2).

![RevF1 lowering the workpiece at station B](docs/learning/figures/v2-bench/delivery.png)

After building V2, start `tools/run_acceptance.sh gazebo-v2 services` and `tools/run_acceptance.sh gazebo-v2 gateway` in separate terminals. Open [Mission Control](http://127.0.0.1:3006) with the operator key from `build/acceptance/profiles/gazebo-v2/.env`. Enable dispatch and create a job. This profile uses automatic grasp and release checks and a separate PostgreSQL volume. Each job starts a fresh simulation in a straight aisle with two known stations.

[Setup, 3D replay and experiments in Turkish](docs/learning/v2-manipulation.md) · [V2 test report](docs/learning/results/v2-bench/report.md) · [Mission Control live view](docs/learning/figures/v2-bench/mission-control.png)

## V1 · Factory navigation and operator-assisted transport

![RevF1 factory showcase rendered in Isaac Sim 6.2](docs/learning/figures/v1-release/closure/factory.png)

![Mission Control operations workspace connected to Gazebo](docs/learning/figures/v1-release/premium-dashboard/desktop-1920.png)

[RevF1 RTX close-up](docs/learning/figures/v1-release/closure/isometric.png) · [Live Isaac Mission Control run](docs/learning/figures/v1-release/closure/isaac-mission.png) · [Live Gazebo transport](docs/learning/figures/v1-release/closure/gazebo-mission.png) · [Measured LiDAR sample](docs/learning/figures/v1-release/closure/lidar.png) · [Full screen dashboard](docs/learning/figures/v1-release/premium-dashboard/factory-fullscreen.png) · [Mobile view](docs/learning/figures/v1-release/premium-dashboard/mobile.png)

Mission Control combines a factory viewport, a tabbed inspector and an operations log. The browser loads a GLB generated from RevF1 CAD meshes. Gazebo SDF and Isaac USD provide the static scene data. AMCL pose, station coordinates, mission states and Nav2 paths come from the running system.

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

## Run Gazebo and Mission Control

Use Ubuntu 24.04 or WSL2 with ROS 2 Jazzy, Gazebo Harmonic, Python 3 and Docker Compose. Use the clean install instructions to install the declared ROS dependencies and build the `build/clean/install` overlay. Docker Desktop on Windows can provide Compose from WSL. [Clean installation](docs/learning/v1-clean-install.md)

From the repository root, run each command in its own terminal:

```bash
tools/run_acceptance.sh gazebo services
tools/run_acceptance.sh gazebo nav
tools/run_acceptance.sh gazebo gateway
```

Open `http://127.0.0.1:3004` using the operator key in the ignored `build/acceptance/profiles/gazebo/.env`. Enable the robot, create a pickup and dropoff job, then confirm loading and unloading. The launcher refuses a second gateway and asks the operator to review or cancel pending work before reconnecting. PostgreSQL retains task history in a named volume.

For SLAM and keyboard driving, stop navigation and run `gazebo mapping` and `gazebo teleop` with the same launcher in separate terminals. The default Gazebo launch opens RViz. Set `SMARTDRIVE_GUI=0` for headless operation. A local STM32 serial emulator is available via `tools/run_acceptance.sh emulator`. [Manual acceptance guide in Turkish](docs/learning/v1-manual-acceptance.md)

## Run Isaac Sim

The Windows Isaac Sim 6.2 runtime uses a separate bridge, ROS domain, operator panel on port 3005 and PostgreSQL volume. Run `tools/run_acceptance.sh isaac dds` in WSL to generate the peer profile, then run the following in separate terminals:

```bash
tools/run_acceptance.sh isaac services
tools/run_acceptance.sh isaac sim
tools/run_acceptance.sh isaac nav
tools/run_acceptance.sh isaac gateway
```

Wait for `BACKEND_READY` before starting Nav2 and for active Nav2 before connecting the gateway. To view the RTX presentation scene, use the separate showcase workflow. [Isaac setup and showcase](docs/learning/v1-clean-install.md#isaac-sim)

To shut down either profile, cancel active work and disarm the robot from the panel. Confirm the robot has stopped, then close the gateway and navigation/simulator terminals with Ctrl+C. Run `tools/run_acceptance.sh gazebo stop` or `tools/run_acceptance.sh isaac stop` to stop only that profile's containers. [Shutdown checklist](docs/learning/v1-manual-acceptance.md#14-kapatma-ve-yeniden-başlatma)

## Release candidate materials

- [V1.0 release notes draft](docs/learning/v1-release-notes-draft.md)
- [Final verification report and raw evidence](docs/learning/results/v1-release/manual-preparation/report.md)
- [Turkish manual acceptance steps](docs/learning/v1-manual-acceptance.md)
- Combined demo `build/closure/smartdrive-v1-demo.mp4` (74.333 s) and Isaac Mission Control demo `build/closure/isaac-mission-control.mp4` (23.375 s). Both local files were decoded end to end. [Playback verification and checksums](docs/learning/results/v1-release/manual-preparation/video-check.json)

## Measured evidence

| Test environment | Result | Record |
|---|---|---|
| Fresh native firmware CMake/CTest, Release | **17/17 passed**; the earlier 16/16 used a stale build tree without the `protocol` test | [V1 report](docs/learning/results/v1-release/report.md) |
| Real Gazebo RevF1 + Nav2 + Mission Control | **3/3** Milestone 6 jobs and **two** earlier V1 single task demos passed | [Mission Control report](docs/learning/results/mission-control/report.md), [V1 report](docs/learning/results/v1-release/report.md) |
| Gazebo cancellation, unreachable goal and API outage | Measured stop and failure/rearm behavior passed | [Safety records](docs/learning/results/mission-control/report.md) |
| Isaac Sim Motion BVH moving obstacle | **5/5** functional checks in one run | [Milestone 5B report](docs/learning/results/isaac/5b/report.md) |
| Isaac Sim long navigation series | **10 successes in 11 attempts; series failed** because one timed out | [Milestone 5B report](docs/learning/results/isaac/5b/report.md) |
| Closure Isaac Sim + Mission Control | **1/1** controlled transport on the low-obstacle map after two failed attempts | [Closure report](docs/learning/results/v1-release/closure/report.md) |
| Independent Jazzy build | **5 projects built** in the official ROS container. Four ROS packages were installed and discovered. The fifth built the CMake firmware lab. | [Clean build record](docs/learning/results/v1-release/manual-preparation/ros-build.log) |
| Final Gazebo and Mission Control acceptance regression | **19/19** live browser checks including one transport, **5/5** persistence checks | [Final verification report](docs/learning/results/v1-release/manual-preparation/report.md) |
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
src/smartdrive_manipulation/ V2 Gazebo approach, docking checks, RGB-D and arm planning
assets/isaac, tools/isaac/  USD factory and isolated Isaac backend
mission-control/            API, database migration, web panel and ROS gateway
docs/learning/              Turkish guides, figures and raw test records
```

## Open engineering work

- Detection of unknown low obstacles remains unresolved. The original Isaac LiDAR map omitted a fixed low obstacle and reproduced Nav2 `ABORTED: 105`. With the obstacle marked in a separate map, one controlled Mission Control transport completed. The first pickup approach still entered recovery once. Repeat reliability remains open.
- Isaac Sim's front support wheel does not maintain continuous PhysX contact. Its strict four point contact test failed; inertia and load distribution remain estimates.
- Gazebo has an intermittent Nav2 replanning failure; a successful regression does not close it.
- The Isaac long mission series is **10/11**, not a passing reliability series. The 8 GB RTX 5060 is below Isaac Sim 6.2's published minimum and reduces real time performance.
- Physical STM32, drivetrain, sensors, payload, battery, stop distance and safety circuitry have not been commissioned. No production, field readiness or safety certification is claimed.

GitHub Actions remains blocked by the account billing issue. This candidate uses local and container evidence.

Next steps are mechanical contact analysis, repeatable long mission reliability runs, Gazebo replanning root cause analysis and supervised physical commissioning. Manual acceptance, project version metadata and distribution licensing await owner decisions before an official tag, GitHub Release or merge.
