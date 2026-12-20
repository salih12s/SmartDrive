#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ ${1:-} == test ]]; then
    python3 -m pytest -q mission-control/tests/test_{factory_gateway,fleet,twin,production}.py
    mkdir -p build/v6
    python3 tools/v6/shift.py | tee build/v6/shift.json
else
    exec python3 mission-control/fleet/server.py "$@"
fi
