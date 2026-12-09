cmake_minimum_required(VERSION 3.16)
project(smartdrive_embedded_lab LANGUAGES C)

include(CTest)
option(SMARTDRIVE_SANITIZERS "Enable ASan and UBSan for native tests" OFF)
option(SMARTDRIVE_HOST_LAB "Build the simulation and native tests" ON)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    add_compile_options(-Wall -Wextra -Wpedantic -Wconversion -Wshadow)
    if(SMARTDRIVE_SANITIZERS)
        add_compile_options(-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
        add_link_options(-fsanitize=address,undefined)
    endif()
endif()

add_library(smartdrive_motor STATIC
    core/pid.c core/motor_control.c core/encoder.c core/state_machine.c core/fault_manager.c)
target_include_directories(smartdrive_motor PUBLIC core)
target_link_libraries(smartdrive_motor PUBLIC m)

if(SMARTDRIVE_HOST_LAB)
    add_library(smartdrive_motor_model STATIC host_lab/motor_model.c)
    target_include_directories(smartdrive_motor_model PUBLIC host_lab)
    target_link_libraries(smartdrive_motor_model PUBLIC m)

    add_executable(smartdrive_lab host_lab/main.c)
    target_link_libraries(smartdrive_lab PRIVATE smartdrive_motor smartdrive_motor_model)

    if(BUILD_TESTING)
        add_executable(motor_tests tests/test_motor.c)
        target_link_libraries(motor_tests PRIVATE smartdrive_motor smartdrive_motor_model)
        foreach(test pid encoder state inputs timeout recovery independent reversal model)
            add_test(NAME ${test} COMMAND motor_tests ${test})
        endforeach()
        add_executable(robot_safety_tests
            tests/test_robot_safety.c stm32/robot_safety.c stm32/command_uart.c stm32/encoder_hal.c)
        target_compile_definitions(robot_safety_tests PRIVATE SMARTDRIVE_SYNTHETIC_ENCODER=1)
        target_include_directories(robot_safety_tests PRIVATE stm32)
        target_link_libraries(robot_safety_tests PRIVATE smartdrive_motor)
        add_test(NAME robot_safety COMMAND robot_safety_tests)
        add_executable(protocol_tests tests/test_protocol.c stm32/protocol.c)
        # The protocol vectors use assert(); keep them active in Release builds.
        if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
            target_compile_options(protocol_tests PRIVATE -UNDEBUG)
        endif()
        target_include_directories(protocol_tests PRIVATE stm32)
        add_test(NAME protocol COMMAND protocol_tests)

        add_executable(control_timer_tests
            tests/test_control_timer.c stm32/control_timer.c stm32/robot_safety.c)
        target_include_directories(control_timer_tests PRIVATE stm32 tests/stm32)
        target_link_libraries(control_timer_tests PRIVATE smartdrive_motor)
        foreach(test period budget apply pending missing)
            add_test(NAME control_timer_${test} COMMAND control_timer_tests ${test})
        endforeach()
        add_test(NAME deterministic_lab
                 COMMAND ${CMAKE_COMMAND} -DLAB=$<TARGET_FILE:smartdrive_lab>
                         -DOUTPUT=${CMAKE_CURRENT_BINARY_DIR}/test-telemetry
                         -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/determinism.cmake)
    endif()
endif()
