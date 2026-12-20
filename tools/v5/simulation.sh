#!/usr/bin/env bash
# Each profile has a separate local DDS domain. The serial port is always a new PTY.
set -eo pipefail
cd "$(dirname "$0")/../.."
source /opt/ros/jazzy/setup.bash
source build/v5/install/local_setup.bash
set -u
profile=${1:?usage: simulation.sh gazebo|stm32-pty [output root]}
root=$(realpath -m "${2:-build/v5}")
case "$profile" in
    gazebo) export ROS_DOMAIN_ID=${SMARTDRIVE_TEST_DOMAIN:-93} ;;
    stm32-pty) export ROS_DOMAIN_ID=88 ;;
    *) exit 2 ;;
esac
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
out="$root/$profile"
mkdir -p "$out"
tmp=$(mktemp -d)
groups=()
cleanup() {
    for pid in "${groups[@]}"; do kill -INT -- "-$pid" 2>/dev/null || true; done
    for i in {1..30}; do
        if ! jobs -pr | grep -q .; then break; fi
        sleep .2
    done
    for pid in "${groups[@]}"; do kill -TERM -- "-$pid" 2>/dev/null || true; done
    wait || true
    rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
start() {
    setsid "$@" &
    groups+=("$!")
}
rm -f "$out/frames.jsonl" "$out/latest.json"
start python3 tools/v5/telemetry.py "$profile" "$out"
if [[ $profile == gazebo ]]; then
    SMARTDRIVE_ROBOT_VARIANT=revf1 bash tools/navigation/run_headless.sh "$root/navigation" all
else
    start python3 tools/hardware/stm32_emulator.py --link "$tmp/pty" --control-socket "$tmp/control.sock" \
        --events "$out/uart.jsonl" >"$out/emulator.log" 2>&1
    for i in {1..100}; do [[ -S $tmp/control.sock && -L $tmp/pty ]] && break; sleep .1; done
    [[ $(readlink -f "$tmp/pty") == /dev/pts/* && -S $tmp/control.sock ]]
    start ros2 launch smartdrive_control hardware.launch.py "serial_port:=$tmp/pty" >"$out/ros.log" 2>&1
    for i in {1..300}; do
        if grep -q 'activated drive' "$out/ros.log"; then break; fi
        sleep .1
    done
    grep -q 'activated drive' "$out/ros.log"
    python3 tools/hardware/integration_test.py --control-socket "$tmp/control.sock" --report "$out/report.json"
fi
python3 - "$out/frames.jsonl" "$profile" <<'PY'
import json, sys
keys = {'pose', 'scan', 'gyro'} if sys.argv[2] == 'gazebo' else {'pose', 'motor'}
with open(sys.argv[1]) as frames:
    if not any(keys <= json.loads(row).keys() for row in frames):
        sys.exit('Incomplete twin telemetry')
PY
python3 tools/v5/replay.py "$profile" --root "$root"
