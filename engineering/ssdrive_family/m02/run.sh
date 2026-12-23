#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
out="$PWD/build/ssdrive_family/m02"
mkdir -p "$out"
export PKG_CONFIG_PATH="$(printf '%s:' /opt/ros/jazzy/opt/*/lib/pkgconfig)${PKG_CONFIG_PATH:-}"
export GZ_PARTITION="ssdrive-m02-$$"
export GZ_IP=127.0.0.1
flags=$(pkg-config --cflags --libs gz-sim8)
# pkg-config returns the compiler and linker arguments for the local Gazebo installation.
read -r -a args <<< "$flags"
c++ -std=c++17 -fPIC engineering/ssdrive_family/m02/fixture.cc -o "$out/fixture" "${args[@]}"
python3 -m engineering.ssdrive_family.m02.experiment
