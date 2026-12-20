#!/usr/bin/env bash
# Keep V2 binaries and traces separate from the V1 acceptance overlay.
set -eo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
case "$*" in
    "") out=build/v2/bench ;;
    --vision) out=build/v2/vision ;;
    --obstacle) out=build/v2/obstacle ;;
    --blocked) out=build/v2/blocked ;;
    --delivery) out=build/v2/delivery ;;
    --factory) out=build/v2/factory ;;
    --wrong-tag) out=build/v2/wrong-tag ;;
    --dock) out=build/v2/dock ;;
    --dock-short) out=build/v2/dock-short ;;
    *) echo "Usage: tools/v2/run.sh [--vision|--obstacle|--blocked|--dock|--dock-short|--delivery|--factory|--wrong-tag]" >&2; exit 2 ;;
esac
source /opt/ros/jazzy/setup.bash
configure=()
if [[ "$out" != build/v2/bench && "$out" != build/v2/vision ]]; then
    tools/v2/local_moveit.sh
    # A previous camera-only build may have configured without MoveIt.
    export V2_REQUIRE_PLANNING=ON
    if ! compgen -G 'build/v2/install/smartdrive_manipulation/lib/smartdrive_manipulation/v2_planning*.so' >/dev/null; then
        configure+=(--cmake-force-configure)
    fi
fi
source tools/v2/moveit_env.sh
colcon --log-base build/v2/log build --build-base build/v2/build \
    --install-base build/v2/install --symlink-install --packages-up-to smartdrive_manipulation \
    "${configure[@]}" --cmake-args -DCMAKE_BUILD_TYPE=Release
source build/v2/install/local_setup.bash
rc=0
ros2 run smartdrive_manipulation pick_place "$@" || rc=$?
# A short approach still has a base trajectory worth replaying.
if [[ $rc != 0 && !( $rc == 2 && "$out" == build/v2/dock* && -f "$out/result.json" ) ]]; then
    exit "$rc"
fi
if [[ -d mission-control/web/node_modules/three ]]; then
    if command -v node.exe >/dev/null && [[ -d mission-control/web/node_modules/@esbuild/win32-x64 ]]; then
        node.exe tools/v2/replay.mjs "$out"
    elif command -v node >/dev/null; then
        node tools/v2/replay.mjs "$out"
    else
        echo '3D replay skipped. Install Node.js for the web dependencies.'
    fi
else
    echo '3D replay skipped. Run npm ci in mission-control/web to enable it.'
fi
exit "$rc"
