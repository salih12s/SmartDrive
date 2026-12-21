cmake_minimum_required(VERSION 3.8)
project(smartdrive_control LANGUAGES C CXX)

find_package(ament_cmake REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(Threads REQUIRED)

add_library(smartdrive_stm32_system SHARED
  src/stm32_system.cpp
  ../../firmware/stm32/protocol.c
)
target_compile_features(smartdrive_stm32_system PUBLIC cxx_std_17)
target_include_directories(smartdrive_stm32_system PRIVATE
  include ../../firmware/stm32
)
ament_target_dependencies(smartdrive_stm32_system
  hardware_interface pluginlib rclcpp rclcpp_lifecycle diagnostic_msgs std_srvs)
target_link_libraries(smartdrive_stm32_system Threads::Threads)
pluginlib_export_plugin_description_file(hardware_interface stm32_hardware.xml)

if(BUILD_TESTING)
  enable_testing()
  add_executable(test_stm32_system test/test_stm32_system.cpp)
  target_compile_features(test_stm32_system PRIVATE cxx_std_17)
  target_include_directories(test_stm32_system PRIVATE include)
  add_test(NAME stm32_command_guard COMMAND test_stm32_system)
endif()

install(TARGETS smartdrive_stm32_system
  LIBRARY DESTINATION lib)

install(DIRECTORY config urdf launch
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
