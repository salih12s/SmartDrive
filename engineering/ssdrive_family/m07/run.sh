#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
python3 -m engineering.ssdrive_family.m07.dispatch
if [[ ! -f build/ssdrive_family/lifted.json ]]; then
    "${FREECAD_PYTHON:-/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe}" "$(wslpath -w "$PWD/engineering/ssdrive_family/cad.py")"
fi
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PWD/engineering/ssdrive_family/m07/isaac.ps1")" -OutputPath "$(wslpath -w "$PWD/build/ssdrive_family/m07")"
