#!/usr/bin/env python3
"""Compile the actual ScanSettings implementation with host-only printer/G-code stubs.

Factory travel/retreat fixtures are the four supported build configurations.
The common margin/lift definitions and the remaining scan configuration comes from firmware.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"

STUB = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <type_traits>
#include "PressureMeasurement.h"
#include "ScanSettings.h"
#include "BedMesh.h"
#include "Constants.h"
struct Printer {
    static float axisSteps[3];
    static float axisLength[2];
    static float stepsPerMm(uint8_t axis) { return axisSteps[axis]; }
    static float axisLengthMm(uint8_t axis) { return axisLength[axis]; }
    static bool debugInfo() { return false; }
};
float Printer::axisSteps[3] = {4.761875f * 32, 4.761875f * 32, 1280.0f};
float Printer::axisLength[2] = {X_LENGTH, Y_LENGTH};
#define PSTR(x) x
struct Com {
    template<class... T> static void printF(T...) {}
    template<class... T> static void printFLN(T...) {}
};
struct GCode {
    int32_t S;
    int M = 0;
    bool present = true;
    explicit GCode(int32_t value) : S(value) {}
    bool hasS() const { return present; }
};
static int invalid = 0;
void showInvalidSyntax(int) { ++invalid; }
namespace Calibration {
const ScanSettings& probeSettings();
void refreshScanGeometry();
short fastApproachStepsAt(float stepsPerMm);
}
'''

CHECKS = r'''
int main() {
    // All ten fixed policy values must be static, not per-instance fields.
    static_assert(!std::is_member_object_pointer<decltype(&ScanSettings::slowStepDelayMs)>::value &&
                  !std::is_member_object_pointer<decltype(&ScanSettings::pressureReadCount)>::value &&
                  !std::is_member_object_pointer<decltype(&ScanSettings::pressureReadDelayMs)>::value &&
                  !std::is_member_object_pointer<decltype(&ScanSettings::pressureTolerance)>::value,
                  "scan policy requires no instance storage");
    const ScanSettings& s = ::Calibration::probeSettings();
    assert(scanStartLiftMm() == 1.0f);
    assert(s.pressureReadCount == 3 && s.pressureReadDelayMs == 15 && s.pressureTolerance == 15);
    PressureMeasurement digitHome;
    digitHome.begin({uint8_t(s.pressureReadCount), s.pressureReadDelayMs, uint16_t(s.pressureTolerance)}, 0);
    assert(digitHome.result() == PressureMeasurement::Result::Pending);
    ::Calibration::refreshScanGeometry();
    const float xy = Printer::stepsPerMm(X_AXIS);
    const float z = Printer::stepsPerMm(Z_AXIS);
    // Independent stock dimensions and actual rounded scan positions.
    static_assert(heatBedScanStepMm == 20, "fixed scan spacing");
    static_assert(COMPENSATION_MESH_MAX_X == EXPECTED_MESH_X &&
                  COMPENSATION_MESH_MAX_Y == EXPECTED_MESH_Y, "compact factory array");
    static_assert(sizeof(short) == 2 &&
                  sizeof(short[COMPENSATION_MESH_MAX_X][COMPENSATION_MESH_MAX_Y]) == EXPECTED_MESH_BYTES,
                  "working mesh payload");
    static_assert(sizeof(short[COMPENSATION_MESH_MAX_X][COMPENSATION_MESH_MAX_Y]) +
                  BedMesh::Storage::payloadOffset == EXPECTED_MESH_BYTES + 28 &&
                  EXPECTED_MESH_BYTES + BedMesh::Storage::payloadOffset <= BedMesh::Storage::sectorSize,
                  "fixed EEPROM sector fits");
    static_assert(BedMesh::Storage::sectorSize == 1536 && BedMesh::Storage::payloadOffset == 28,
                  "unchanged EEPROM layout");
    const auto checkAxis = [](const ScanSettings::Axis& axis, float steps, float length, long capacity) {
        assert(axis.strideSteps > 0 && axis.maxPositionSteps >= axis.startSteps);
        const long intervals = (axis.maxPositionSteps - axis.startSteps) / axis.strideSteps;
        const long rawLastIndex = 2 + intervals;
        const long lastPosition = axis.startSteps + intervals * axis.strideSteps;
        // Scan headers round positive millimetres; prepareGrid shifts away
        // the unused left/front cell or adds a copy at each outer edge.
        const bool padStart = short(float(axis.startSteps) / steps + 0.5f) > 0;
        const bool padEnd = short(float(lastPosition) / steps + 0.5f) < short(length);
        const long paddedLastIndex = rawLastIndex - !padStart + padEnd;
        assert(rawLastIndex < capacity && paddedLastIndex < capacity);
    };
    for (float scale : {0.5f, 1.0f, 2.0f, 1.001f, 0.999f}) {
        Printer::axisSteps[X_AXIS] = xy * scale;
        Printer::axisSteps[Y_AXIS] = xy * scale;
        ::Calibration::refreshScanGeometry();
        checkAxis(s.x, Printer::axisSteps[X_AXIS], X_LENGTH, COMPENSATION_MESH_MAX_X);
        checkAxis(s.y, Printer::axisSteps[Y_AXIS], Y_LENGTH, COMPENSATION_MESH_MAX_Y);
    }
    Printer::axisSteps[X_AXIS] = Printer::axisSteps[Y_AXIS] = xy;
    ::Calibration::refreshScanGeometry();
    assert(s.x.startSteps == long(xy * (NUM_EXTRUDER == 2 ? 0 : 15)));
    assert(s.x.maxPositionSteps == long(xy * (X_LENGTH - (NUM_EXTRUDER == 2 ? 0 : 5))));
    assert(s.y.startSteps == long(xy * 30));
    assert(s.y.maxPositionSteps == long(xy * (Y_LENGTH - 5)));
    assert(s.x.strideSteps == long(xy * 20) && s.y.strideSteps == long(xy * 20));
    assert(s.fastApproachSteps == -25);
    assert(s.fastRetreatSteps == short(z * expectedFastRetreatMm));
    assert(s.slowRetreatSteps == 5 && s.maxTravelSteps == uint16_t(z * Z_ENDSTOP_DRIVE_OVER));
    assert(s.fastStepDelayMs == 1 && s.slowStepDelayMs == 100 && s.idleDelayMs == 250);
    assert(s.contactPressureDelta == 10 && s.retryPressureDelta == 5);
    assert(s.idlePressureMin == -7500 && s.idlePressureMax == 7500);
    assert(s.pressureReadCount == 3 && s.pressureReadDelayMs == 15 && s.pressureTolerance == 15);

    for (float lift : {0.3f, 6.0f}) {
        setScanStartLiftMm(lift);
        ::Calibration::refreshScanGeometry();
        assert(scanStartLiftMm() == lift && s.startLiftMm == lift);
        assert(s.x.strideSteps == long(xy * 20) && s.y.strideSteps == long(xy * 20));
        assert(s.fastApproachSteps == -25 && s.contactPressureDelta == 10);
    }
    // Panel XY microstep changes and M206 geometry take effect on the next scan.
    Printer::axisSteps[X_AXIS] = xy / 2;
    Printer::axisSteps[Y_AXIS] = xy * 2;
    Printer::axisSteps[Z_AXIS] = 40000.0f / Z_ENDSTOP_DRIVE_OVER;
    Printer::axisLength[Y_AXIS] -= 10;
    ::Calibration::refreshScanGeometry();
    assert(s.x.strideSteps == long(20 * Printer::axisSteps[X_AXIS]));
    assert(s.y.startSteps == long(30 * Printer::axisSteps[Y_AXIS]));
    assert(s.y.strideSteps == long(20 * Printer::axisSteps[Y_AXIS]));
    assert(s.y.maxPositionSteps == long((Y_LENGTH - 15) * Printer::axisSteps[Y_AXIS]));
    assert(s.maxTravelSteps > INT16_MAX &&
           s.maxTravelSteps == uint16_t(Z_ENDSTOP_DRIVE_OVER * Printer::axisSteps[Z_AXIS]));
    assert(s.fastApproachSteps == ::Calibration::fastApproachStepsAt(Printer::axisSteps[Z_AXIS]));
    assert(s.startLiftMm == 6.0f);
    std::puts("ScanSettings defaults, live geometry and lift retention: PASS");
}
'''


def main():
    firmware = (FW / "ScanSettings.cpp").read_text(encoding="utf-8")
    firmware = re.sub(r'^#include "[^"]+"\s*$', "", firmware, flags=re.M)
    geometry = (FW / "ScanGeometry.h").read_text(encoding="utf-8")
    constants = "\n".join(re.findall(
        r"^constexpr int heatBedScan(?:XStart|XEnd|YStart|YEnd|Step)Mm = [^;]+;",
        geometry, flags=re.M))
    assert constants.count(";") == 5
    capacities = "\n".join(re.findall(r"^#define COMPENSATION_MESH_MAX_[XY] .+$", geometry, flags=re.M))
    assert len(capacities.splitlines()) == 2
    variants = (
        ("RF1000", 1, 245, 245, "0.8f", "0.2f", 15, 14, 420),
        ("RF2000", 2, 180, 245, "1.3f", "0.1f", 13, 14, 364),
        ("RF2000v2", 2, 170, 290, "3.0f", "0.2f", 12, 16, 384),
        ("RF2000-X44", 1, 230, 245, "1.3f", "0.1f", 14, 14, 392),
    )
    with TemporaryDirectory(prefix="rfx-scan-settings-") as temp:
        build = Path(temp)
        for name, tools, x, y, travel, retreat, mesh_x, mesh_y, mesh_bytes in variants:
            source = build / "scan-settings.cpp"
            source.write_text("#include <initializer_list>\n"
                              + f"#define NUM_EXTRUDER {tools}\n#define X_LENGTH {x}\n#define Y_LENGTH {y}\n"
                              + f"#define Z_ENDSTOP_DRIVE_OVER {travel}\n#define MOTHERBOARD DEVICE_TYPE_{name.split('-')[0]}\n"
                              + f"constexpr float expectedFastRetreatMm = {retreat};\n"
                              + f"#define X_MAX_LENGTH_PRINT X_LENGTH\n#define Y_MAX_LENGTH Y_LENGTH\n"
                              + f"#define EXPECTED_MESH_X {mesh_x}\n#define EXPECTED_MESH_Y {mesh_y}\n#define EXPECTED_MESH_BYTES {mesh_bytes}\n"
                              + STUB + constants + "\n" + capacities + "\n" + firmware + CHECKS, encoding="utf-8")
            exe = build / "scan-settings"
            print(name, flush=True)
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-I", str(FW), str(source), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    main()
