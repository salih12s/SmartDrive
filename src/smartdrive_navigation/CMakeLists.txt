cmake_minimum_required(VERSION 3.8)
project(smartdrive_navigation)

find_package(ament_cmake REQUIRED)
install(DIRECTORY launch config behavior_trees maps rviz worlds DESTINATION share/${PROJECT_NAME})
ament_package()
