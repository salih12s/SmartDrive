FROM ros:jazzy-ros-base
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential cmake python3-colcon-common-extensions ros-jazzy-hardware-interface \
    ros-jazzy-pal-statistics ros-jazzy-pal-statistics-msgs ros-jazzy-ament-lint-auto \
    ros-jazzy-ament-lint-common ros-jazzy-diagnostic-msgs ros-jazzy-std-srvs \
    ros-jazzy-gz-sim-vendor ros-jazzy-ament-cmake-pytest ros-jazzy-xacro \
    ros-jazzy-moveit-core ros-jazzy-ompl pybind11-dev \
    ros-jazzy-nav2-controller ros-jazzy-nav2-planner ros-jazzy-nav2-navfn-planner \
    ros-jazzy-nav2-regulated-pure-pursuit-controller python3-yaml \
    python3-numpy python3-opencv \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace
COPY firmware firmware
COPY src src
SHELL ["/bin/bash", "-c"]
RUN source /opt/ros/jazzy/setup.bash && colcon build --symlink-install --event-handlers console_direct+
