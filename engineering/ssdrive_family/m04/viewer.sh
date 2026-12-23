#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
python3 -m engineering.ssdrive_family.m04.viewer
modules="$PWD/mission-control/web/node_modules"
license="$(cat "$modules/three/LICENSE")"
if [[ -x "$modules/.bin/esbuild" ]]; then
    export NODE_PATH="$modules"
    bundler="$modules/.bin/esbuild"
else
    export NODE_PATH="$(wslpath -w "$modules")"
    export WSLENV="${WSLENV:+$WSLENV:}NODE_PATH"
    bundler="$PWD/build/ssdrive_family/esbuild.exe"
    install -m 755 "$modules/@esbuild/win32-x64/esbuild.exe" "$bundler"
fi
cd engineering/ssdrive_family/m04
"$bundler" viewer.js --bundle --minify --outfile=viewer.bundle.js --banner:js="/*! $license */"
