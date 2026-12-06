#!/usr/bin/env bash
# Run from an environment with ROS 2 Jazzy and the SmartDrive workspace sourced.
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 {nominal|noise_bias|slip|faults} output-directory" >&2
  exit 2
fi

profile=$1
output=$(realpath -m "$2")
launch_args=(headless:=true evaluation:=true)
validation_args=()
case "$profile" in
  nominal) ;;
  noise_bias)
    launch_args+=(gyro_bias:=0.045 gyro_stddev:=0.03)
    validation_args+=(--gyro-bias 0.045 --gyro-stddev 0.03)
    ;;
  slip)
    launch_args+=(left_wheel_slip:=8.0)
    ;;
  faults)
    launch_args+=(validation_inputs:=true)
    ;;
  *)
    echo "Unknown profile: $profile" >&2
    exit 2
    ;;
esac

mkdir -p "$output"
export ROS_DOMAIN_ID="${SMARTDRIVE_TEST_DOMAIN:-87}"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export GZ_PARTITION="smartdrive-fusion-$profile-$$"
export ROS_LOG_DIR="$output/ros-log"
export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
runner=$(dirname "$(realpath "$0")")

setsid ros2 launch smartdrive_simulation sensor_fusion.launch.py "${launch_args[@]}" \
  > "$output/gazebo.log" 2>&1 &
sim_pid=$!
cleanup() {
  kill -TERM "$sim_pid" 2>/dev/null || true
  for ((attempt = 0; attempt < 24; ++attempt)); do
    if ! kill -0 -- "-$sim_pid" 2>/dev/null; then
      break
    fi
    sleep .25
  done
  kill -KILL -- "-$sim_pid" 2>/dev/null || true
  wait "$sim_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

python3 "$runner/validate.py" --profile "$profile" --output "$output" "${validation_args[@]}" \
  | tee "$output/validation.log"
