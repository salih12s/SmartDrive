#!/usr/bin/env bash
# Optional user-local overlay for an existing Jazzy development installation.
# apt verifies the archives against the configured package index. No sudo or
# system package changes. Native dependencies must already be installed.
set -euo pipefail
export LC_ALL=C
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
mkdir -p build/v2/moveit
cd build/v2/moveit
required=()
for name in moveit_core ompl; do
    if [[ ! -d /opt/ros/jazzy/share/$name && ! -d overlay/opt/ros/jazzy/share/$name ]]; then
        required+=("ros-jazzy-${name//_/-}")
    fi
done
if [[ ${#required[@]} -eq 0 ]]; then exit 0; fi
work=$(mktemp -d "$PWD/setup.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
cd "$work"
apt-get -s --no-install-recommends install "${required[@]}" > resolution.txt
mapfile -t packages < <(awk '/^Inst / {print $2}' resolution.txt)
for package in "${packages[@]}"; do
    if [[ "$package" != ros-jazzy-* ]]; then
        echo "Missing native dependency $package. Install ros-jazzy-moveit-core and ros-jazzy-ompl with apt." >&2
        exit 1
    fi
done
apt-get download "${packages[@]}"
for package in ./*.deb; do dpkg-deb -x "$package" overlay; done
for package in "${required[@]}"; do
    name=${package#ros-jazzy-}
    test -d "overlay/opt/ros/jazzy/share/${name//-/_}"
done
mkdir -p ../overlay
cp -a overlay/. ../overlay/
