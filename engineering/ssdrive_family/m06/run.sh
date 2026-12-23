#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
export ROS_DOMAIN_ID=$((110 + $$ % 60))
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export ROS_LOG_DIR=$PWD/build/ssdrive_family/m06/log
mkdir -p "$ROS_LOG_DIR"
engineering/ssdrive_family/m05/run.sh host
python3 -m engineering.ssdrive_family.m06.transfer
