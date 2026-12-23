#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
"${FREECAD_PYTHON:-/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe}" "$(wslpath -w "$PWD/assembly.py")"
"${BLENDER_EXE:-/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}" -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$(wslpath -w "$PWD/../studio.py")" -- --internal
