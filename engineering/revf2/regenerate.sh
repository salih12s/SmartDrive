#!/usr/bin/env bash
# WSL with the Windows FreeCAD 1.1 and Blender 5.3 runtimes.
set -euo pipefail
cd "$(dirname "$0")/../.."
freecad="${FREECAD_PYTHON:-/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe}"
blender="${BLENDER_EXE:-/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
"$freecad" "$(wslpath -w "$PWD/engineering/revf2/cad.py")"
python3 tools/revf1/prepare_dashboard.py
mkdir -p docs/learning/figures/revf2
"$blender" -b --factory-startup --disable-autoexec --python-exit-code 1 \
    -P "$(wslpath -w "$PWD/engineering/revf2/studio.py")"
