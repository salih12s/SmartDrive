foreach(run first second)
    file(MAKE_DIRECTORY "${OUTPUT}/${run}")
    execute_process(COMMAND "${LAB}" "${OUTPUT}/${run}" RESULT_VARIABLE result)
    if(NOT result STREQUAL "0")
        message(FATAL_ERROR "Experiment run failed: ${result}")
    endif()
endforeach()
foreach(scenario step_load modes reverse saturation encoder_fault timeout)
    execute_process(
        COMMAND "${CMAKE_COMMAND}" -E compare_files "${OUTPUT}/first/${scenario}.csv"
                "${OUTPUT}/second/${scenario}.csv"
        RESULT_VARIABLE result)
    if(NOT result STREQUAL "0")
        message(FATAL_ERROR "Telemetry differs: ${scenario}")
    endif()
endforeach()
