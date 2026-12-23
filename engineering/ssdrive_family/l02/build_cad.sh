#!/bin/bash
set -eu
cd "$(dirname "$0")"
"${FREECAD_PYTHON:-/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe}" "$(wslpath -w "$PWD/cad_l02.py")"
