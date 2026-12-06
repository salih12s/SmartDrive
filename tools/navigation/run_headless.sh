#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Usage: $0 OUTPUT_DIRECTORY [all|mapping|navigation] (source ROS Jazzy and the workspace first)" >&2
  exit 2
fi
output=$(realpath -m "$1")
runner=$(dirname "$(realpath "$0")")
mkdir -p "$output"
export ROS_DOMAIN_ID="${SMARTDRIVE_TEST_DOMAIN:-93}"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export GZ_PARTITION="smartdrive-navigation-$$"
export ROS_LOG_DIR="$output/ros"
export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
export LP_NUM_THREADS="${LP_NUM_THREADS:-3}"
pid=
cleanup() {
  if [[ -n $pid ]]; then
    kill -TERM "$pid" 2>/dev/null || true
    for ((attempt=0; attempt<40; ++attempt)); do
      if ! kill -0 -- "-$pid" 2>/dev/null; then break; fi
      sleep .25
    done
    kill -KILL -- "-$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
    pid=
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

run_mode() {
  local mode=$1
  shift
  setsid ros2 launch smartdrive_navigation factory.launch.py "mode:=$mode" \
    "robot_variant:=${SMARTDRIVE_ROBOT_VARIANT:-legacy}" evaluation:=true "$@" > "$output/$mode.gazebo.log" 2>&1 &
  pid=$!
  if python3 "$runner/validate.py" "$mode" "$output" 2>&1 | tee "$output/$mode.validation.log"; then
    cleanup
  else
    return 1
  fi
}

case "${2:-all}" in
  all|mapping|navigation) ;;
  *) echo "Unknown phase: $2" >&2; exit 2 ;;
esac
if [[ ${2:-all} != navigation ]]; then
  run_mode mapping
fi
if [[ ${2:-all} != mapping ]]; then
  if [[ ! -s $output/factory.yaml ]]; then
    echo "Missing map: $output/factory.yaml" >&2
    exit 1
  fi
  run_mode navigation "map:=$output/factory.yaml" scan_topic:=/navigation/test_scan
fi
