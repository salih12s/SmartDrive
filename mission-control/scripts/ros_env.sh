#!/usr/bin/env bash
# Source from the repository root in every Gazebo/Nav2/gateway terminal.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  echo 'Source this file: source mission-control/scripts/ros_env.sh' >&2
  exit 2
fi
mc_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source /opt/ros/jazzy/setup.bash
if [[ -f "$mc_root/build/hardware/ros-install/setup.bash" ]]; then
  # Optional local development overlay from the hardware milestone.
  source "$mc_root/build/hardware/ros-install/setup.bash"
fi
if [[ -f "$mc_root/install/setup.bash" &&
      -f "$mc_root/install/smartdrive_description/share/smartdrive_description/urdf/smartdrive_revf1.urdf.xacro" ]]; then
  source "$mc_root/install/setup.bash"
fi
mc_nav="$mc_root/build/navigation/deps/root"
mc_control="$mc_root/build/m2/root"
mc_python="$mc_root/build/mission-control/deps/root/usr/lib/python3/dist-packages"
if [[ -d "$mc_control/opt/ros/jazzy" && -d "$mc_nav/opt/ros/jazzy" ]]; then
  export AMENT_PREFIX_PATH="$mc_control/opt/ros/jazzy:$mc_nav/opt/ros/jazzy:${AMENT_PREFIX_PATH:-}"
  export PYTHONPATH="$mc_python:$mc_control/opt/ros/jazzy/lib/python3.12/site-packages:$mc_nav/opt/ros/jazzy/lib/python3.12/site-packages:${PYTHONPATH:-}"
  export LD_LIBRARY_PATH="$mc_control/opt/ros/jazzy/lib:$mc_control/usr/lib/x86_64-linux-gnu:$mc_nav/usr/lib:$mc_nav/usr/lib/x86_64-linux-gnu:$mc_nav/opt/ros/jazzy/lib:$mc_nav/opt/ros/jazzy/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
  export PATH="$mc_control/opt/ros/jazzy/bin:$mc_nav/opt/ros/jazzy/bin:$PATH"
  export GZ_SIM_SYSTEM_PLUGIN_PATH="$mc_control/opt/ros/jazzy/lib:${GZ_SIM_SYSTEM_PLUGIN_PATH:-}"
fi
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-61}"
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
