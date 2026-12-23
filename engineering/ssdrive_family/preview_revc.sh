#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
freecad="${FREECAD_PYTHON:-/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe}"
blender="${BLENDER_EXE:-/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
"$freecad" "$(wslpath -w "$PWD/previews.py")" "$@"
"$blender" -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$(wslpath -w "$PWD/studio.py")" -- --revc "$@"
