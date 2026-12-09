# SmartDrive V1.0 · Release notes draft

SmartDrive V1.0 brings together a CAD-derived autonomous mobile robot, two simulators, a ROS 2 navigation stack and a single-robot operator console. The candidate is intended for simulation, engineering review and supervised manual acceptance.

## Included

- RevF1 STEP source and derived OBJ, USD and GLB assets for the differential-drive robot, sensors and support wheels. Simulated mass and inertia use the documented engineering estimates.
- ROS 2 Jazzy, Gazebo Harmonic and NVIDIA Isaac Sim 6.2 backends, with shared EKF, SLAM Toolbox, AMCL, Nav2 and TF2.
- STM32 C11 firmware, watchdog and fault handling, versioned UART with CRC and heartbeat, `ros2_control` interface and a local serial emulator.
- ASP.NET Core 10, EF Core, PostgreSQL, SignalR, React and TypeScript Mission Control. The RevF1 3D viewport shows pose, heading and the active Nav2 path. Operators can queue, cancel and confirm transport steps.
- Separate local Gazebo and Isaac operating profiles, with dedicated ROS domains, Compose projects, local credentials and database volumes. The gateway rejects duplicate startup and asks operators to resolve pending work before reconnecting.
- English project overview, Turkish technical portfolio, clean installation instructions and a 14-step Turkish manual acceptance guide.

## Validation evidence

| Check | Result |
|---|---|
| Clean firmware Release CTest | 17/17 passed, including `protocol`. |
| Clean Jazzy container build | 5/5 projects built. Four ROS packages were installed and discovered. The fifth project built the plain CMake firmware lab executable. |
| Mission Control production build | .NET publish and React/TypeScript production build passed in Docker. |
| Final real Gazebo mission and browser regression | One complete transport, 19/19 browser checks and 5/5 checks after restarting the API and PostgreSQL. |
| Isaac Sim navigation, earlier recorded runs | Motion BVH moving obstacle checks 5/5. One controlled Mission Control transport completed using the fixed-obstacle map after two failed attempts. Long mission suite 10/11, overall failed. |
| Demo playback | The 74.333 s combined demo and 23.375 s Isaac Mission Control demo decoded end to end. |

[Final verification and exact evidence](results/v1-release/manual-preparation/report.md) · [Earlier Isaac and Gazebo engineering closure](results/v1-release/closure/report.md)

## Known limitations

The front support wheel intermittently loses PhysX contact. Gazebo replanning can still fail intermittently. Detection of unknown low obstacles remains open. The local clean WSL build needs missing Jazzy packages, and CI jobs remain blocked by the known GitHub account billing issue. Physical STM32, motor, payload, battery, sensor and safety verification remain outstanding. Mission Control and firmware provide software protections for their respective environments. V1 is a simulation prototype with no field or safety certification.

## Before publication

1. Record the operator's manual acceptance results.
2. Decide the product version metadata scope. ROS packages and the frontend currently declare `0.1.0`. Keep the UART protocol version independent.
3. Confirm project and redistributable asset licensing. The repository currently has no root license.
4. Approve the final commit and the official merge, tag, Release and media publication separately.

[Manual acceptance guide](v1-manual-acceptance.md) · [Clean installation](v1-clean-install.md)
