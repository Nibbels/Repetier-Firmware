#!/usr/bin/env python3
"""Check actual factory controller initializers as C++11 constant expressions.

The oracle freezes the pre-CU-014 field values, not the new constructor or
configuration macros. The existing linked AVR/boot gates separately check
actual image resources, startup and runtime behavior.
"""
import os
from pathlib import Path
import subprocess

FW = Path(__file__).resolve().parents[1] / "Repetier"


def section(source, start, end):
    a = source.index(start)
    return source[a:source.index(end, a)]


# Independent pre-change values: max C, drive max/min, P/I/D, PWM cap.
V1 = "275, 130, 30, 37.52f, 10.0f, 35.18f, 255"
V2 = "275, 120, 30, 12.5f, 3.2f, 18.0f, 255"
V3 = "275, 120, 30, 17.11f, 2.05f, 35.75f, 255"
BED_OLD = "150, 80, 5, 53.74f, 7.48f, 96.52f, 255"
BED_V2 = "150, 80, 5, 34.0f, 0.015f, 110.0f, 255"

PREFIX = r'''
#include <math.h>
#include <float.h>
#include <string.h>
#include <stdint.h>
#include <type_traits>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "BedTemperatureLimit.h"
#include "HotendTemperatureLimit.h"
#include "PidPower.h"
#include "ThermalEmergency.h"
using millis_t = uint32_t;
struct HAL {
    static uint32_t timeInMilliseconds();
    class HeaterSample;
};
'''

CHECK = r'''
// All retained non-static controller fields are covered, including the two
// calibration bytes that formerly relied on omitted aggregate members.
// CU046 moves the independent pause lifetime state out of this object.
constexpr bool matches(const TemperatureController& c, uint8_t channel,
                       uint8_t sensor, uint16_t cutoff, uint8_t maxDrive,
                       uint8_t minDrive, float p, float i, float d, uint8_t cap) {
    return c.pwmIndex == channel && c.sensorType == sensor && c.heaterCutoffC == cutoff
        && c.currentTemperature == 0 && c.currentTemperatureC == 0 && c.targetTemperatureC == 0
        && c.lastTemperatureUpdate == 0 && c.tempIState == 0
        && c.pidDriveMax == maxDrive && c.pidDriveMin == minDrive
        && c.pidPGain == p && c.pidIGain == i && c.pidDGain == d && c.pidMax == cap
        && c.tempIStateLimitMax == 0 && c.tempIStateLimitMin == 0
        && !c.pidHistoryValid && c.previousTemperature == 0 && c.filteredSlope == 0
        && c.flags == 0 && c.lastDecoupleTest == 0 && c.lastDecoupleTemp == 0
        && c.tunedSensorType == 0 && c.tunedPowerLimit == 0;
}
static_assert(std::is_standard_layout<TemperatureController>::value, "controller layout");
static_assert(std::is_trivially_copyable<TemperatureController>::value, "controller copy/layout");
static_assert(std::is_trivially_destructible<TemperatureController>::value, "no startup teardown");
static_assert(tempController[0] == &extruder[0].tempControl, "E0 channel");
#if NUM_EXTRUDER > 1
static_assert(tempController[1] == &extruder[1].tempControl, "E1 channel");
#endif
static_assert(tempController[NUM_EXTRUDER] == &heatedBedController, "bed channel");
'''


def main():
    header = (FW / "Extruder.h").read_text()
    source = (FW / "Extruder.cpp").read_text()
    controller = section(header, "constexpr int TEMPERATURE_CONTROLLER_FLAG_DECOUPLE_FULL",
                         "}; // TemperatureController") + "};\n"
    offsets = section(header, "class ToolOffsets {", "class Extruder;")
    fields = section(header, "    uint8_t id;", "    // Select the tool before either edge")
    cutoff = section(source, "constexpr uint16_t bedHeaterCutoffC", "\n\n")
    # Compile the actual global initializer tokens as constexpr objects.
    # This proves the C++11 constant-expression property for each selected
    # profile rather than assuming it from a constructor declaration alone.
    initializers = source[source.index("Extruder extruder[NUM_EXTRUDER] = {"):]
    initializers = initializers.replace("Extruder extruder[", "constexpr Extruder extruder[", 1)
    initializers = initializers.replace("TemperatureController heatedBedController =",
                                        "constexpr TemperatureController heatedBedController =", 1)
    initializers = initializers.replace("TemperatureController* tempController[",
                                        "constexpr const TemperatureController* tempController[", 1)
    loop_count = next(line for line in header.splitlines()
                      if line.startswith("#define NUM_TEMPERATURE_LOOPS "))
    program = (PREFIX + loop_count + "\n" + controller + offsets + "struct Extruder {\n"
               + fields + "};\n" + cutoff + "\n" + initializers + CHECK)
    variants = [
        ("RF1000", 1, [], (3, V2), None, BED_OLD),
        ("RF2000", 2, [], (3, V2), (3, V2), BED_OLD),
        ("RF2000v2", 2, [], (13, V3), (13, V3), BED_V2),
        ("RF2000", 1, ["-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"],
         (3, V2), None, BED_OLD),
        ("RF2000v2", 2, ["-DEXT0_HOTEND_PROFILE=HotendProfiles::v1",
                        "-DEXT1_HOTEND_PROFILE=HotendProfiles::v2",
                        "-DEXT0_TEMPSENSOR_TYPE=8", "-DEXT1_TEMPSENSOR_TYPE=3"],
         (8, V1), (3, V2), BED_V2),
        ("RF1000", 1, ["-DEXT0_HOTEND_PROFILE=HotendProfiles::v3", "-DEXT0_TEMPSENSOR_TYPE=13"],
         (13, V3), None, BED_OLD),
    ]
    for board, count, extra, e0, e1, bed in variants:
        oracle = f'static_assert(NUM_EXTRUDER == {count}, "tool count");\n'
        oracle += f'static_assert(matches(extruder[0].tempControl, 0, {e0[0]}, {e0[1]}), "E0 snapshot");\n'
        if e1 is not None:
            oracle += f'static_assert(matches(extruder[1].tempControl, 1, {e1[0]}, {e1[1]}), "E1 snapshot");\n'
        oracle += f'static_assert(matches(heatedBedController, {count}, 3, {bed}), "bed snapshot");\n'
        flags = [os.environ.get("CXX", "c++"), "-std=c++11", "-I", str(FW),
                 "-DMOTHERBOARD=DEVICE_TYPE_" + board, *extra, "-x", "c++", "-fsyntax-only", "-"]
        subprocess.run(flags, input=program + oracle, text=True, check=True)
        print(f"{board}/{count} {extra}: constant initialization and all controller fields PASS", flush=True)


if __name__ == "__main__":
    main()
