cmake_minimum_required(VERSION 3.12)
project(Repetier NONE)

# Preserve the existing RF selection options; the native path uses the
# same checked recovery link as the command-line build.
option(RF1000 "Build for the RF1000 printer" OFF)
option(RF2000 "Build for the RF2000 printer" OFF)
option(RF2000v2 "Build for the RF2000v2 printer" OFF)
option(RF2000_X44 "RF2000 single hotend, EEPROM port modes (historical target name)" OFF)

set(selected "")
foreach(board RF1000 RF2000 RF2000v2 RF2000_X44)
    if(${board})
        list(APPEND selected "${board}")
    endif()
endforeach()
list(LENGTH selected selected_count)
if(NOT selected_count EQUAL 1)
    message(FATAL_ERROR "Select exactly one of RF1000, RF2000, RF2000v2, RF2000_X44")
endif()
string(REPLACE "_" "-" selected "${selected}")

find_package(Python3 REQUIRED COMPONENTS Interpreter)
set(AVR_BIN_DIR "" CACHE PATH "Pinned AVR GCC 7.3.0 toolchain bin directory")
set(RFX_BOOTLOADER_HEX "" CACHE FILEPATH "Pinned STK500v2 replay fixture HEX")
if(NOT EXISTS "${AVR_BIN_DIR}/avr-gcc" OR NOT EXISTS "${RFX_BOOTLOADER_HEX}")
    message(FATAL_ERROR "Set AVR_BIN_DIR and RFX_BOOTLOADER_HEX (see docs/native-avr.md)")
endif()

get_filename_component(repo "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
set(evidence "${CMAKE_CURRENT_BINARY_DIR}/native-evidence")
set(hex "${CMAKE_CURRENT_BINARY_DIR}/Repetier.hex")
file(GLOB sources CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/*.cpp" "${CMAKE_CURRENT_SOURCE_DIR}/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/*.c" "${CMAKE_CURRENT_SOURCE_DIR}/*.S"
    "${CMAKE_CURRENT_SOURCE_DIR}/*.ino")
file(GLOB verifier CONFIGURE_DEPENDS "${repo}/tools/task0034/*.py" "${repo}/tools/task0034/*.cjs")
add_custom_command(
    OUTPUT "${hex}" "${evidence}/summary.json"
    COMMAND "${CMAKE_COMMAND}" -E remove_directory "${evidence}"
    COMMAND "${Python3_EXECUTABLE}" "${repo}/tools/task0039-native-build.py" "${evidence}"
            --avr-bin "${AVR_BIN_DIR}" --bootloader "${RFX_BOOTLOADER_HEX}" --board "${selected}"
    COMMAND "${CMAKE_COMMAND}" -E copy "${evidence}/${selected}/build/Repetier.ino.hex" "${hex}"
    DEPENDS ${sources} ${verifier} "${repo}/tools/task0039-native-build.py"
            "${repo}/tools/task0003-baseline.py" "${RFX_BOOTLOADER_HEX}"
    VERBATIM)
add_custom_target(Repetier ALL DEPENDS "${hex}" "${evidence}/summary.json")
