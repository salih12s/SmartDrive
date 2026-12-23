#!/usr/bin/env bash
# Use the M-10 force-controlled steering fixture.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
out=build/ssdrive_family/m10_chassis
mkdir -p "$out"
export PKG_CONFIG_PATH="$(printf '%s:' /opt/ros/jazzy/opt/*/lib/pkgconfig)${PKG_CONFIG_PATH:-}"
export GZ_IP=127.0.0.1
flags=$(pkg-config --cflags --libs gz-sim8)
read -r -a args <<< "$flags"
c++ -std=c++17 -fPIC engineering/ssdrive_family/m10/fixture.cc -o "$out/fixture" "${args[@]}"
python3 -m engineering.ssdrive_family.m10.chassis.departure "$@"
