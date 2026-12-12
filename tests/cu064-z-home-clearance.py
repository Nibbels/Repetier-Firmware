#!/usr/bin/env python3
"""CU-064: replay the actual Z-homing Y-clearance predicate.

Actual Printer::isZHomeSafe, XYMotion motor snapshot and existing numeric
domain checks. Y reference, settings admission and mesh/scan state are
fixture inputs, not a second reference owner. G28 orchestration and tool
recovery remain covered by their existing replays. The experimental XY
owner comparison is archived at b85fe01cfadbec6ae9fe4c7d9c67c32432c79d3b.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
header = (FW / "Printer.h").read_text(encoding="utf-8")
start = header.index("    static inline uint8_t isZHomeSafe() {")
end = header.index("    } // isZHomeSafe", start) + len("    } // isZHomeSafe")
predicate = header[start:end]

HARNESS = r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <limits>
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "MotionNumericDomain.h"

static bool irq = true;
struct InterruptProtectedBlock {
    const bool saved = irq;
    InterruptProtectedBlock() { irq = false; }
    ~InterruptProtectedBlock() { irq = saved; }
};
#include "XYMotion.h"

static bool settings = true, scanning = false, yHomed = false;
static int32_t meshTop = 0;
static float yScale = XYAXIS_STEPS_PER_MM, yLength = Y_MAX_LENGTH;
static unsigned cases = 0;
static long bedMeshHighestZSteps() { return meshTop; }
static bool heatBedScanRunning() { return scanning; }
namespace EepromZones {
bool machineSettingsReady() { return settings; }
}
class Printer {
public:
    static XYMotion xyMotion;
    static uint8_t isAxisHomed(int8_t axis) {
        assert(axis == Y_AXIS);
        return yHomed ? 2 : 0; // historical Y mask
    }
    static float stepsPerMm(uint8_t axis) {
        assert(axis == Y_AXIS);
        return yScale;
    }
    static float axisLengthMm(uint8_t axis) {
        assert(axis == Y_AXIS);
        return yLength;
    }
#include "predicate.inc"
};
XYMotion Printer::xyMotion;

static void check(int32_t motor, int32_t nominal, bool expected) {
    Printer::xyMotion.setMotorSteps(Y_AXIS, motor);
    Printer::xyMotion.setNominalSteps(Y_AXIS, nominal);
    assert(bool(Printer::isZHomeSafe()) == expected);
    assert(irq);
    ++cases;
}

int main() {
    // All valid cases use an independent physical-coordinate oracle.
    // Deliberately disagree with the nominal position to catch a change
    // of coordinate owner. The exact product is evaluated in host double.
    for(float scale : {XYAXIS_STEPS_PER_MM / 2, XYAXIS_STEPS_PER_MM,
                       XYAXIS_STEPS_PER_MM * 2, 80.0f, 100.0f, 152.125f,
                       305.25f, 152.2f, std::nextafter(152.2f, 0.0f),
                       std::nextafter(152.2f, 200.0f)}) {
        assert(MotionNumericDomain::axisResolution(scale, ACCELERATION_MIN_XY, ACCELERATION_MAX_XY));
        assert(MotionNumericDomain::cartesianGeometry(scale, Y_MAX_LENGTH, 0));
        yScale = scale;
        const int32_t limit = int32_t(5.0 * double(scale));
        const int32_t factory = int32_t(5.0 * double(XYAXIS_STEPS_PER_MM));
        for(int32_t motor : {-1, 0, limit-1, limit, limit+1, factory-1, factory,
                             factory+1, 500, 2000, INT32_MIN, INT32_MAX})
        for(int32_t top : {-1, 0, 1})
        for(bool homed : {false, true})
        for(bool scan : {false, true}) {
            meshTop = top;
            yHomed = homed;
            scanning = scan;
            const bool expected = top <= 0 || scan || (homed && double(motor) <= 5.0 * double(scale));
            check(motor, motor < limit ? limit+100 : 0, expected);
        }
    }

    // Negative controls for both historical and naive calibrated expressions.
    meshTop = 1;
    yHomed = true;
    scanning = false;
    yScale = XYAXIS_STEPS_PER_MM / 2;
    assert(500.0 / double(yScale) > 5.0 && 500 <= 5 * XYAXIS_STEPS_PER_MM);
    check(500, 0, false);

    volatile float roundedScale = 152.2f;
    assert(5.0f * roundedScale == 761.0f && 5.0 * double(roundedScale) < 761.0);
    yScale = roundedScale;
    check(760, 900, true);
    check(761, 0, false);

    // Invalid/unadmitted geometry cannot supply the Y-reference exemption.
    // Nonpositive mesh and the designated scan exemption remain unchanged.
    for(float invalid : {0.0f, -1.0f, 1.0f, 200000.0f,
                         std::numeric_limits<float>::infinity(),
                         std::numeric_limits<float>::quiet_NaN(),
                         std::numeric_limits<float>::denorm_min()}) {
        yScale = invalid;
        for(int32_t motor : {-1, 0, 500})
        for(int32_t top : {-1, 0, 1})
        for(bool scan : {false, true}) {
            meshTop = top;
            scanning = scan;
            check(motor, 0, top <= 0 || scan);
        }
    }
    yScale = XYAXIS_STEPS_PER_MM;
    for(int32_t top : {-1, 0, 1})
    for(bool scan : {false, true}) {
        meshTop = top;
        scanning = scan;
        settings = false;
        check(0, 0, top <= 0 || scan);
        settings = true;
        yLength = 0.0f;
        check(0, 0, top <= 0 || scan);
        yLength = Y_MAX_LENGTH;
        check(0, 0, true);
    }
    std::printf("CU-064 %s/%d: %u physical Y-clearance cases PASS\n",
                UI_PRINTER_NAME, NUM_EXTRUDER, cases);
}
'''
with TemporaryDirectory(prefix="cu064-z-home-clearance-") as directory:
    work = Path(directory)
    (work / "predicate.inc").write_text(predicate, encoding="utf-8")
    (work / "replay.cpp").write_text(HARNESS, encoding="utf-8")
    profiles = [
        (model, count, [])
        for model in ("RF1000", "RF2000", "RF2000v2")
        for count in (1, 2)
    ] + [("RF2000", 1, ["-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"])]
    for model, count, extra in profiles:
        exe = work / "replay"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(FW),
                        "-DMOTHERBOARD=DEVICE_TYPE_" + model,
                        f"-DNUM_EXTRUDER={count}", *extra,
                        str(work / "replay.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=20)
