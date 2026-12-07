#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$(realpath "$0")")/../.."
command -v wslpath >/dev/null || { echo 'Run from WSL with Windows Isaac Sim installed.' >&2; exit 2; }
command -v powershell.exe >/dev/null || { echo 'powershell.exe unavailable.' >&2; exit 2; }
mkdir -p build/isaac assets/isaac/robot
python3 tools/revf1/prepare_isaac.py build/isaac/revf1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w tools/isaac/import_revf1.ps1)"
test -s build/isaac/usd/smartdrive_revf1/smartdrive_revf1.usda
cp -a build/isaac/usd/smartdrive_revf1/. assets/isaac/robot/
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w tools/isaac/build_factory.ps1)"
test -s assets/isaac/factory.usda
