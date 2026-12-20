#!/usr/bin/env bash
# Foreground simulator and gateway sessions for V1 manual acceptance.
set -eo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

usage() {
    cat <<'USAGE'
Usage:
  tools/run_acceptance.sh gazebo services|mapping|nav|teleop|gateway|shell|status|logs|stop
  tools/run_acceptance.sh isaac  services|dds|sim|nav|gateway|shell|status|logs|stop
  tools/run_acceptance.sh gazebo-v3|isaac-v3 services|gateway|status|logs|stop
  tools/run_acceptance.sh gazebo-v2 services|gateway|status|logs|stop
  tools/run_acceptance.sh emulator

Gazebo: ROS domain 64, API 8084, panel 3004.
Isaac: ROS domain 65, API 8085, panel 3005.
Gazebo V2: per-run ROS domain, API 8086, panel 3006. Build via tools/v2/run.sh --delivery.
Gazebo V3: API 8087, panel 3007. Isaac V3: API 8088, panel 3008.
Build the shared V3 worker library via tools/v2/run.sh --factory.
ROS install: build/clean/install, or SMARTDRIVE_ROS_INSTALL.
To use the already verified local development overlay: SMARTDRIVE_ACCEPT_LEGACY=1.
Set SMARTDRIVE_GUI=0 for headless mapping or navigation. Set SMARTDRIVE_MAP
to an absolute map YAML path for a different Gazebo or Isaac map.
USAGE
}

lock() {
    # One process of each role per profile and Linux user, even across clones.
    local lock_dir="${XDG_RUNTIME_DIR:-/tmp}/smartdrive-acceptance-$UID"
    (umask 077; mkdir -p "$lock_dir")
    if [[ ! -O "$lock_dir" || -L "$lock_dir" ]]; then
        echo "Unsafe lock directory: $lock_dir" >&2
        exit 1
    fi
    exec {acceptance_lock}>"$lock_dir/$1.lock"
    if ! flock -n "$acceptance_lock"; then
        echo "SmartDrive $1 already running in another terminal." >&2
        exit 1
    fi
}

if [[ ${1:-} == emulator && $# == 1 ]]; then
    lock emulator
    work="$root/build/acceptance/emulator"
    mkdir -p "$work"
    exec python3 tools/hardware/stm32_emulator.py --link "$work/serial" \
        --control-socket "$work/control.sock" --events "$work/events.jsonl"
fi
if [[ $# != 2 ]]; then usage; exit 2; fi

profile="$1"
action="$2"
case "$profile" in
    gazebo-v2|gazebo-v3|isaac-v3)
        api_port=8086; web_port=3006
        if [[ $profile == gazebo-v3 ]]; then api_port=8087; web_port=3007; fi
        if [[ $profile == isaac-v3 ]]; then api_port=8088; web_port=3008; fi
        case "$action" in services|gateway|status|logs|stop) ;; *) usage; exit 2 ;; esac
        ;;
    gazebo) domain=64; api_port=8084; web_port=3004 ;;
    isaac)  domain=65; api_port=8085; web_port=3005 ;;
    *) usage; exit 2 ;;
esac
project="smartdrive-accept-$profile"
profile_dir="$root/build/acceptance/profiles/$profile"
profile_env="$profile_dir/.env"
dds="$profile_dir/fastdds.xml"
api="http://127.0.0.1:$api_port"

compose() {
    local config="$root/mission-control/compose.yaml"
    local envfile="$profile_env"
    local engine=docker
    if ! command -v docker >/dev/null || ! docker info >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
        if ! command -v docker.exe >/dev/null || ! command -v wslpath >/dev/null; then
            echo "Docker Compose or Windows Docker Desktop is required." >&2
            return 1
        fi
        engine=docker.exe
        config="$(wslpath -w "$config")"
        envfile="$(wslpath -w "$envfile")"
    fi
    # Profile parameters stay fixed even if the calling terminal has exported
    # settings for the earlier demo projects.
    env -u POSTGRES_PASSWORD -u MISSION_OPERATOR_KEY -u MISSION_GATEWAY_KEY \
        WSLENV="${WSLENV:+$WSLENV:}MISSION_BACKEND:MISSION_API_PORT:MISSION_WEB_PORT" \
        MISSION_BACKEND="$profile" MISSION_API_PORT="$api_port" MISSION_WEB_PORT="$web_port" \
        "$engine" compose --project-name "$project" --env-file "$envfile" -f "$config" "$@"
}

ros_environment() {
    local install_dir="${SMARTDRIVE_ROS_INSTALL:-$root/build/clean/install}"
    unset AMENT_PREFIX_PATH COLCON_PREFIX_PATH CMAKE_PREFIX_PATH PYTHONPATH LD_LIBRARY_PATH
    if [[ ${SMARTDRIVE_ACCEPT_LEGACY:-0} == 1 ]]; then
        source mission-control/scripts/ros_env.sh
    else
        if [[ ! -f "$install_dir/setup.bash" ]]; then
            echo "Build the clean ROS workspace first. See docs/learning/v1-clean-install.md." >&2
            exit 1
        fi
        source /opt/ros/jazzy/setup.bash
        source "$install_dir/setup.bash"
    fi
    export ROS_DOMAIN_ID="$domain" RMW_IMPLEMENTATION=rmw_fastrtps_cpp SMARTDRIVE_HARDWARE_DOMAIN_ID=0
    unset ROS_LOCALHOST_ONLY ROS_AUTOMATIC_DISCOVERY_RANGE ROS_STATIC_PEERS
    unset FASTRTPS_DEFAULT_PROFILES_FILE FASTDDS_DEFAULT_PROFILES_FILE
    if [[ $profile == isaac ]]; then
        if [[ ! -s $dds ]]; then
            echo "Run tools/run_acceptance.sh isaac dds first." >&2
            exit 1
        fi
        export FASTRTPS_DEFAULT_PROFILES_FILE="$dds"
    fi
}

check_gateway() {
    python3 - "$profile_env" "$profile" "$api" <<'PY'
import json
import os
from pathlib import Path
import sys
from urllib.error import URLError
from urllib.request import Request, urlopen

env_path, backend, api = sys.argv[1:]
try:
    values = dict(line.split("=", 1) for line in Path(env_path).read_text().splitlines()
                  if line and not line.startswith("#"))
    if values["MISSION_BACKEND"] != backend:
        raise ValueError("Profile/backend mismatch")
    request = Request(f"{api}/api/state", headers={"X-Api-Key": values["MISSION_OPERATOR_KEY"]})
    with urlopen(request, timeout=4) as response:
        state = json.load(response)
    if state["backend"] != backend:
        raise ValueError("Unexpected API backend on the configured port")
    if state["robot"]["status"] != "OFFLINE":
        raise ValueError("A gateway is online. Stop that gateway and wait for OFFLINE")
    if state["pendingMissions"]:
        raise ValueError("Review or cancel pending tasks in the panel before starting the gateway")
    env = dict(os.environ, MISSION_BACKEND=backend, MISSION_API_URL=api,
               MISSION_GATEWAY_KEY=values["MISSION_GATEWAY_KEY"])
except (OSError, URLError, KeyError, ValueError) as error:
    raise SystemExit(f"Mission Control gateway startup refused: {error}") from None
gateway = "delivery_gateway.py" if backend == "gazebo-v2" else "mission_gateway.py"
if backend.endswith("-v3"):
    gateway = "factory_gateway.py"
os.execve(sys.executable, [sys.executable, "mission-control/gateway/" + gateway], env)
PY
}

case "$action" in
    dds)
        [[ $profile == isaac ]] || { usage; exit 2; }
        lock "$profile-sim"
        lock "$profile-nav"
        lock "$profile-gateway"
        # Default Windows NAT pair in WSL2. Supply both overrides for other network layouts.
        win_ip="${SMARTDRIVE_WINDOWS_IP:-}"
        wsl_ip="${SMARTDRIVE_WSL_IP:-}"
        if [[ -z $win_ip && -z $wsl_ip ]]; then
            win_ip="$(ip -4 route show default | awk 'NR==1 {print $3}')"
            [[ -n $win_ip ]] || { echo "Set SMARTDRIVE_WINDOWS_IP and SMARTDRIVE_WSL_IP." >&2; exit 1; }
            wsl_ip="$(ip -4 route get "$win_ip" | awk '{for(i=1;i<NF;i++) if($i=="src") {print $(i+1); exit}}')"
        fi
        [[ -n $win_ip && -n $wsl_ip ]] || { echo "Set both DDS peer IPs." >&2; exit 1; }
        exec python3 tools/isaac/fastdds_profile.py --windows-host-ip "$win_ip" --wsl-ip "$wsl_ip" --output "$dds"
        ;;
    sim)
        [[ $profile == isaac ]] || { usage; exit 2; }
        lock "$profile-sim"
        [[ -s $dds ]] || { echo "Run tools/run_acceptance.sh isaac dds first." >&2; exit 1; }
        seconds="${SMARTDRIVE_ISAAC_SECONDS:-900}"
        [[ $seconds =~ ^[1-9][0-9]{0,3}$ ]] || { echo "Invalid Isaac wall time." >&2; exit 2; }
        exec powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$root/tools/isaac/run_ros_factory.ps1")" \
            -DomainId "$domain" -ProfilePath "$(wslpath -w "$dds")" -Seconds "$seconds" \
            -NoCamera -NoMovingCart -ReportPath "$(wslpath -w "$profile_dir/performance.json")"
        ;;
    services)
        lock "$profile-compose"
        lock "$profile-gateway"
        if [[ ! -f $profile_env ]]; then
            python3 mission-control/scripts/init_env.py --backend "$profile" --output "$profile_env"
        fi
        if ! awk -v expected="MISSION_BACKEND=$profile" '$0==expected {found=1} END {exit !found}' "$profile_env"; then
            echo "The existing profile backend does not match. Review $profile_env." >&2
            exit 1
        fi
        compose up -d --build
        python3 - "$api" <<'PY'
import sys
from time import monotonic, sleep
from urllib.request import urlopen

deadline = monotonic() + 30
while monotonic() < deadline:
    try:
        with urlopen(f"{sys.argv[1]}/health", timeout=2) as response:
            if response.status == 200:
                break
    except OSError:
        pass
    sleep(0.5)
else:
    raise SystemExit("Mission Control API did not become ready. Check this profile's logs.")
PY
        printf 'Panel: http://127.0.0.1:%s | API: %s | Operator key file: %s\n' "$web_port" "$api" "$profile_env"
        ;;
    status|logs|stop)
        [[ -f $profile_env ]] || { echo "Profile has not been initialized." >&2; exit 1; }
        case "$action" in
            status) compose ps ;;
            logs) compose logs --tail=60 ;;
            stop)
                lock "$profile-compose"
                lock "$profile-gateway"
                compose stop
                ;;
        esac
        ;;
    mapping|nav)
        if [[ $action == mapping && $profile != gazebo ]]; then usage; exit 2; fi
        lock "$profile-nav"
        ros_environment
        headless=true
        rviz=false
        if [[ ${SMARTDRIVE_GUI:-1} == 1 ]]; then
            rviz=true
            if [[ $profile == gazebo ]]; then headless=false; fi
        fi
        mode=navigation
        if [[ $action == mapping ]]; then mode=mapping; fi
        if [[ $profile == isaac ]]; then
            map="${SMARTDRIVE_MAP:-$root/src/smartdrive_navigation/maps/isaac_factory_low_obstacle.yaml}"
        else
            map="${SMARTDRIVE_MAP:-$root/src/smartdrive_navigation/maps/factory.yaml}"
        fi
        exec python3 - ros2 launch smartdrive_navigation factory.launch.py backend:="$profile" robot_variant:=revf1 \
            mode:="$mode" map:="$map" headless:="$headless" rviz:="$rviz" <<'PY'
import os
import signal
import subprocess
import sys
import time

# ROS launch can exit on startup errors while its children keep running.
# Only this supervisor keeps the acceptance lock, until its process group stops.
stop_signal = None

def request_stop(signum, _frame):
    global stop_signal
    stop_signal = signum

signal.signal(signal.SIGINT, request_stop)
signal.signal(signal.SIGTERM, request_stop)
process = subprocess.Popen(sys.argv[1:], start_new_session=True, close_fds=True)

def signal_group(signum):
    try:
        os.killpg(process.pid, signum)
    except ProcessLookupError:
        return False
    return True

while process.poll() is None and stop_signal is None:
    time.sleep(0.1)

for signum, grace in ((stop_signal or signal.SIGINT, 5), (signal.SIGTERM, 3)):
    if not signal_group(signum):
        break
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline and signal_group(0):
        process.poll()
        time.sleep(0.1)
    if not signal_group(0):
        break
else:
    signal_group(signal.SIGKILL)

status = process.wait()
if stop_signal is not None:
    raise SystemExit(128 + stop_signal)
raise SystemExit(status if status >= 0 else 128 - status)
PY
        ;;
    gateway)
        lock "$profile-gateway"
        if [[ $profile == gazebo-v2 || $profile == *-v3 ]]; then
            source /opt/ros/jazzy/setup.bash
            source tools/v2/moveit_env.sh
            source build/v2/install/local_setup.bash
        else
            ros_environment
        fi
        check_gateway
        ;;
    teleop)
        [[ $profile == gazebo ]] || { usage; exit 2; }
        lock "$profile-teleop"
        ros_environment
        if ! ros2 node list --no-daemon | awk '$0=="/slam_toolbox" {ok=1} $0=="/bt_navigator" {nav=1} END {exit !(ok && !nav)}'; then
            echo "Start Gazebo mapping first and stop any Nav2 session before manual driving." >&2
            exit 1
        fi
        exec ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \
            -p stamped:=true -p use_sim_time:=true -p frame_id:=base_link \
            -p speed:=0.18 -p turn:=0.6 -r cmd_vel:=/cmd_vel
        ;;
    shell)
        ros_environment
        printf 'SmartDrive %s ROS_DOMAIN_ID=%s; type exit to close the ROS shell.\n' "$profile" "$ROS_DOMAIN_ID"
        exec bash --noprofile --norc -i
        ;;
    *) usage; exit 2 ;;
esac
