#!/usr/bin/env bash
set -euo pipefail
output=$(realpath -m "${1:-build/navigation/validation-revf1-drive}")
mkdir -p "$output"
export ROS_DOMAIN_ID="${SMARTDRIVE_TEST_DOMAIN:-94}"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export GZ_PARTITION="smartdrive-revf1-drive-$$"
export ROS_LOG_DIR="$output/ros"
export LIBGL_ALWAYS_SOFTWARE=1
export OMP_NUM_THREADS=2
setsid ros2 launch smartdrive_navigation factory.launch.py mode:=mapping robot_variant:=revf1 \
  evaluation:=true headless:=true > "$output/gazebo.log" 2>&1 &
pid=$!
cleanup() { kill -TERM -- "-$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; }
trap cleanup EXIT
python3 "$(dirname "$0")/drive_check.py" "$output"
