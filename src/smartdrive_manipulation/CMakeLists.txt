cmake_minimum_required(VERSION 3.16)
project(smartdrive_manipulation)

find_package(ament_cmake REQUIRED)
# WSL may expose Windows CMake packages (e.g. Conda protobuf) through PATH.
if(DEFINED ENV{WSL_DISTRO_NAME})
  set(CMAKE_FIND_USE_SYSTEM_ENVIRONMENT_PATH FALSE)
endif()
find_package(gz_sim_vendor REQUIRED)
find_package(gz-sim8 REQUIRED)

add_executable(bench_physics src/bench_physics.cpp)
target_compile_features(bench_physics PRIVATE cxx_std_17)
target_link_libraries(bench_physics PRIVATE gz-sim8::gz-sim8)
install(TARGETS bench_physics DESTINATION lib/${PROJECT_NAME})
install(PROGRAMS scripts/pick_place.py DESTINATION lib/${PROJECT_NAME} RENAME pick_place)
install(FILES scripts/rgbd.py scripts/obstacle.py scripts/docking.py scripts/station_nav.py scripts/delivery.py scripts/fiducial.py
        scripts/workpiece.py scripts/deep_vision.py scripts/part_mlp.npz
        scripts/factory_nav.py scripts/factory_ops.py scripts/shift_control.py scripts/factory_dispatch.py
        DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY config urdf worlds DESTINATION share/${PROJECT_NAME})

# The original physics and RGB-D experiments can run without MoveIt.
set(planning_mode QUIET)
if("$ENV{V2_REQUIRE_PLANNING}" STREQUAL "ON")
  set(planning_mode REQUIRED)
endif()
find_package(moveit_core ${planning_mode})
find_package(ompl ${planning_mode})
find_package(Python3 ${planning_mode} COMPONENTS Interpreter Development.Module)
find_package(pybind11 ${planning_mode})
if(moveit_core_FOUND AND ompl_FOUND AND Python3_FOUND AND pybind11_FOUND)
  pybind11_add_module(v2_planning NO_EXTRAS src/v2_planning.cpp)
  target_compile_features(v2_planning PRIVATE cxx_std_17)
  target_link_libraries(v2_planning PRIVATE moveit_core::moveit_planning_scene ompl::ompl)
  install(TARGETS v2_planning LIBRARY DESTINATION lib/${PROJECT_NAME})
endif()

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(pick_place_tests test/test_pick_place.py TIMEOUT 480)
  if(TARGET v2_planning)
    ament_add_pytest_test(planning_tests test/test_planning.py TIMEOUT 220)
    ament_add_pytest_test(docking_tests test/test_docking.py TIMEOUT 320)
    ament_add_pytest_test(delivery_tests test/test_delivery.py TIMEOUT 500)
    ament_add_pytest_test(factory_tests test/test_factory.py TIMEOUT 590)
  endif()
endif()

ament_package()
