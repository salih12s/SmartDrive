#!/usr/bin/env bash
# Run in WSL with Windows FreeCAD 1.1 installed; no Gazebo required.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
freecad="${FREECAD_PYTHON:-/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe}"
source_step="$repo/engineering/revf1/source/SD-V1_RevF1_Integrated.step"
measurements="$repo/engineering/revf1/measurements/parts.json"
mesh_dir="$repo/src/smartdrive_description/meshes/revf1"
"$freecad" "$(wslpath -w "$repo/engineering/revf1/inspect_step.py")" \
  "$(wslpath -w "$measurements")" "$(wslpath -w "$source_step")"
python3 "$repo/engineering/revf1/calculate_mass.py"
"$freecad" "$(wslpath -w "$repo/engineering/revf1/export_meshes.py")" \
  "$(wslpath -w "$mesh_dir")" "$(wslpath -w "$source_step")"
python3 "$repo/engineering/revf1/split_materials.py" "$mesh_dir"
