#!/usr/bin/env bash
# Simulation-only entry points. The dashboard can run without a ROS installation.
set -eo pipefail
cd "$(dirname "$0")/../.."
case "${1:-panel}" in
    panel)
        exec python3 mission-control/fleet/server.py "${@:2}"
        ;;
    build)
        source /opt/ros/jazzy/setup.bash
        tools/v2/local_moveit.sh
        source tools/v2/moveit_env.sh
        export V2_REQUIRE_PLANNING=ON
        colcon --log-base build/v5/colcon-log build --build-base build/v5/build \
            --install-base build/v5/install --symlink-install --packages-up-to smartdrive_manipulation \
            --cmake-args -DCMAKE_BUILD_TYPE=Release
        ;;
    factory)
        source /opt/ros/jazzy/setup.bash
        source tools/v2/moveit_env.sh
        source build/v5/install/local_setup.bash
        export SMARTDRIVE_VISION=deep
        ros2 run smartdrive_manipulation pick_place --factory --output build/v5/pick
        ;;
    transfer) exec tools/v5/transfer.sh ;;
    stm32-pty|gazebo) exec tools/v5/simulation.sh "$1" ;;
    test)
        python3 -m pytest -q mission-control/tests/test_{factory_gateway,fleet,twin}.py
        cmake -S firmware -B build/v5/firmware -DSMARTDRIVE_SANITIZERS=ON
        cmake --build build/v5/firmware --parallel 4
        ctest --test-dir build/v5/firmware --output-on-failure --no-tests=error
        ;;
    all)
        for phase in build test stm32-pty gazebo factory transfer; do
            tools/v5/run.sh "$phase"
        done
        ;;
    *) echo 'Usage: tools/v5/run.sh [panel|build|test|stm32-pty|gazebo|factory|transfer|all]' >&2; exit 2 ;;
esac
