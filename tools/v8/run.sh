#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/v8
case "${1:-}" in
  isaac|live|check)
    mode=$1
    if [[ "$mode" == isaac ]]; then
      mode=replay
      python3 tools/v8/trace.py build/v8/trace.json
    else
      curl --fail --silent --output /dev/null "http://127.0.0.1:${2:-3018}/api/hall" || { echo 'Start tools/v8/run.sh first.' >&2; exit 1; }
    fi
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PWD/tools/v8/isaac.ps1")" -OutputPath "$(wslpath -w "$PWD/build/v8")" -Mode "$mode" -Port "${2:-3018}"
    ;;
  shift)
    python3 tools/v6/shift.py --hall | tee build/v8/shift.json
    ;;
  test)
    python3 -m pytest -q mission-control/tests/test_hall.py
    ;;
  *)
    runtime=node
    if [[ -d mission-control/web/node_modules/@esbuild/win32-x64 ]] && command -v node.exe >/dev/null; then
      runtime=node.exe
    fi
    if [[ ! -d mission-control/web/node_modules/esbuild ]]; then
      echo 'Install the web dependencies with npm ci in mission-control/web.' >&2
      exit 1
    fi
    (cd mission-control/web && "$runtime" tests/bundle_hall.mjs)
    exec python3 mission-control/fleet/server.py --hall --port 3018 --db build/v8/hall.sqlite3 "$@"
    ;;
esac
