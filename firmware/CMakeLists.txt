cmake_minimum_required(VERSION 3.13)

# The SDK import has to come before project(): it sets the cross toolchain. Without PICO_SDK_PATH it does nothing.
include(pico_sdk_import.cmake)

project(pi_cemaker C CXX ASM)
set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)

if (COMMAND pico_sdk_init)
    message(STATUS "Pico SDK found! Configuring RP2040 firmware target 'pi_cemaker_fw'...")
    pico_sdk_init()

    add_executable(pi_cemaker_fw
        src/main.c
        src/usb_descriptors.c
        src/telemetry.c
        src/power_mgr.c
        src/cli.c
        src/bq25798.c
    )

    target_include_directories(pi_cemaker_fw PRIVATE
        ${CMAKE_CURRENT_LIST_DIR}/include
    )

    target_compile_definitions(pi_cemaker_fw PRIVATE
        PICO_ON_DEVICE=1
    )

    target_link_libraries(pi_cemaker_fw
        pico_stdlib
        hardware_i2c
        hardware_gpio
        hardware_watchdog
        tinyusb_device
    )

    pico_enable_stdio_usb(pi_cemaker_fw 0)
    pico_enable_stdio_uart(pi_cemaker_fw 0)

    pico_add_extra_outputs(pi_cemaker_fw)
else()
    message(STATUS "Pico SDK not active. Configuring host test target 'pi_cemaker_test'...")
endif()

# Host targets are only configured without the Pico SDK (they need a hosted libc).
if(NOT COMMAND pico_sdk_init)
    # Host unit test and validation suite target (can be built on any host machine)
    add_executable(pi_cemaker_test
        tests/test_hid_and_power.c
        src/usb_descriptors.c
        src/telemetry.c
        src/power_mgr.c
        src/cli.c
    )

    target_include_directories(pi_cemaker_test PRIVATE
        ${CMAKE_CURRENT_LIST_DIR}/include
        ${CMAKE_CURRENT_LIST_DIR}/tests/mock
    )

    target_compile_definitions(pi_cemaker_test PRIVATE
        PICO_ON_DEVICE=0
        HOST_TEST=1
    )

    # Gauge math (include/gauge.h, header-only)
    add_executable(test_gauge tests/test_gauge.c)
    target_include_directories(test_gauge PRIVATE ${CMAKE_CURRENT_LIST_DIR}/include)

    # Host interactive CLI runner
    add_executable(pi_cemaker_cli
        tests/sim_cli_runner.c
        src/usb_descriptors.c
        src/telemetry.c
        src/power_mgr.c
        src/cli.c
    )

    target_include_directories(pi_cemaker_cli PRIVATE
        ${CMAKE_CURRENT_LIST_DIR}/include
        ${CMAKE_CURRENT_LIST_DIR}/tests/mock
    )

    target_compile_definitions(pi_cemaker_cli PRIVATE
        PICO_ON_DEVICE=0
        HOST_TEST=1
    )
endif()
