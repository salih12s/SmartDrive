#!/usr/bin/env bash
# Run from any directory. Build the tracked revision in a clean ROS image.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
revision="${1:-HEAD}"
context="$(mktemp -d)"
trap 'rm -rf -- "$context"' EXIT
git -C "$repo" archive "$revision" src firmware | tar -x -C "$context"
cp "$repo/tools/ros/clean-build.Dockerfile" "$context/Dockerfile"
if command -v docker >/dev/null && docker info >/dev/null 2>&1; then
    docker build --progress plain -t smartdrive-closure-ros:local "$context"
elif command -v docker.exe >/dev/null; then
    docker.exe build --progress plain -t smartdrive-closure-ros:local "$(wslpath -w "$context")"
else
    echo "An accessible Docker daemon is required." >&2
    exit 1
fi
