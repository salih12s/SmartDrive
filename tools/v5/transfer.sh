#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/../.."
source /opt/ros/jazzy/setup.bash
source build/v5/install/local_setup.bash
root=${1:-build/v5}
out="$root/transfer"
mkdir -p "$out"
xacro src/smartdrive_manipulation/urdf/smartdrive_v2.urdf.xacro >"$out/mobile.urdf"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PWD/tools/v5/transfer.ps1")" \
    -OutputPath "$(wslpath -w "$(realpath "$out")")"
python3 tools/v5/replay.py transfer --root "$root"
