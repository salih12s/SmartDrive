# Source after ROS Jazzy. A system MoveIt install needs no extra paths.
prefix="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/build/v2/moveit/overlay/opt/ros/jazzy"
if [[ -d "$prefix/share" && ( ! -d /opt/ros/jazzy/share/moveit_core || ! -d /opt/ros/jazzy/share/ompl ) ]]; then
    export CMAKE_PREFIX_PATH="$prefix${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
    export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
unset prefix
