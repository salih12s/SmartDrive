#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/../.."
source /opt/ros/jazzy/setup.bash
source build/v2/install/local_setup.bash
out=${1:-build/v4/mechanics}
mkdir -p "$out"
python3 tools/v4/validate.py "$out"
xacro src/smartdrive_manipulation/urdf/smartdrive_v2.urdf.xacro >"$out/mobile.urdf"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PWD/tools/v4/mechanics.ps1")" \
    -OutputPath "$(wslpath -w "$(realpath "$out")")"
