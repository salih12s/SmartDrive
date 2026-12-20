#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ ${1:-} == test ]]; then
    python3 -m pytest -q mission-control/tests/test_{factory_gateway,fleet,twin,production,insights}.py
    mkdir -p build/v6
    python3 tools/v6/shift.py | tee build/v6/shift.json
elif [[ ${1:-} == compare ]]; then
    mkdir -p build/v65
    python3 tools/v6_5/compare.py | tee build/v65/comparison.json
else
    exec python3 mission-control/fleet/server.py "$@"
fi
