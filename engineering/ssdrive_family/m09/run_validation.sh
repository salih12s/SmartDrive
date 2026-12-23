#!/usr/bin/env bash
# Use the existing force-controlled test fixture with new M-09 inputs.
set -euo pipefail
cd "$(dirname "$0")/../../.."
out=build/ssdrive_family/m09_validation
mkdir -p "$out"
export PKG_CONFIG_PATH="$(printf '%s:' /opt/ros/jazzy/opt/*/lib/pkgconfig)${PKG_CONFIG_PATH:-}"
export GZ_IP=127.0.0.1
flags=$(pkg-config --cflags --libs gz-sim8)
read -r -a args <<< "$flags"
c++ -std=c++17 -fPIC engineering/ssdrive_family/m02/fixture.cc -o "$out/fixture" "${args[@]}"
python3 -m engineering.ssdrive_family.m09.validation "$@"
