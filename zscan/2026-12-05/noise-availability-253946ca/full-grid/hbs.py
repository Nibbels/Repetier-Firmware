#!/usr/bin/env python3
"""Run the pinned HBS caller against the dynamic-plant and real gauge host adapter."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def build(root, work):
    root = root.resolve()
    fixture = (root / "tests/heat-bed-scan.cpp").read_text()
    harness = (root / "tests/scan-beta-dynamics.cpp").read_text()
    fixture = fixture[:fixture.index("int main(int argc")]
    fixture = replace_once(fixture, '#include "scan-traverse-plant.h"', '''#include "scan-traverse-plant.h"
#include "scan-dynamic-plant.h"
#include <cstdlib>
#include <vector>
#define I2C_ADDRESS_STRAIN_GAUGE 0x49

namespace {
constexpr double truthUm = -499.609375;
constexpr double stepUm = 1000.0 / 1280.0;
ScanDynamic::Config config;
ScanDynamic::Plant plant(config, 0, truthUm);
ScanDynamic::Aperture adc;
bool checkedReady = false, disconnected = false, stuckBusy = false;
unsigned conversions = 0, saturations = 0, recoveryHoming = 0;
int maxAdcMagnitude = 0;
double conversionMs = 125;
uint64_t elapsedUs = 0;
double peakAt[10][10]{};
bool deferred[10][10]{};
unsigned deferredCells = 0;
void advanceUs(uint32_t us);
void modelStep(int sign);
}
''')
    fixture = replace_once(fixture, "ScanStrainGauge strainGauge;", "StrainGauge strainGauge;")
    fixture = fixture.replace("strainGauge.disconnected", "disconnected").replace("Printer::disconnected", "disconnected")
    fixture = replace_once(fixture, "if (y)\n        ++homedXY;", """if (!x && y && !z) ++recoveryHoming;
    if (y)
        ++homedXY;""")
    fixture = replace_once(fixture, "++homedZ;", """++homedZ;
        plant.moveTo(0);""")
    # Point ownership is observed at the new XY destination. Keep the previous
    # cell's peak if the caller moves to the next location in the publication tick.
    fixture = replace_once(fixture, "if (++visits > 1)", """peakAt[xyMotor[X_AXIS]/100-1][xyMotor[Y_AXIS]/100-1] = 0;
        if (++visits > 1)""")
    fixture = replace_once(fixture, "void updateDigitCompensation(int16_t) {", """
void advanceUs(uint32_t us) {
    adc.advance(plant, double(us) / 1000);
    elapsedUs += us;
    HAL::now = uint32_t(elapsedUs / 1000);
}
void modelStep(int sign) {
    const auto before = HAL::now;
    advanceUs(200);
    Printer::zMotion.position += sign;
    plant.moveTo(Printer::zMotion.position * stepUm);
    int x = Printer::xyMotor[X_AXIS] / 100 - 1, y = Printer::xyMotor[Y_AXIS] / 100 - 1;
    if (x >= 0 && y >= 0 && x < 10 && y < 10)
        peakAt[x][y] = std::max(peakAt[x][y], plant.force());
    if (before != HAL::now)
        Printer::strainGauge.service(HAL::now, Calibration::scanPressure.conversionMode(HAL::now));
}
void updateDigitCompensation(int16_t) {""")
    fixture = replace_once(fixture, "acceptedAt = Printer::strainGauge.latestStart();", """
    StrainGauge::Sample s;
    assert(Printer::strainGauge.latest(HAL::now,s) == StrainGauge::Availability::Ready);
    acceptedAt = s.startedAtMs;""")
    fixture = replace_once(fixture, """lastMoveAt = HAL::now;
    moved = true;
    Printer::zMotion.position += distance;""", """for (long i=0;i<std::abs(distance);++i)
        modelStep(distance > 0 ? 1 : -1);
    lastMoveAt = HAL::now;
    moved = true;""")
    # The scripted fixture's old mechanical contact reference is fixed at
    # -122.5 steps. Its publication checks should use the new plant's truth.
    a = fixture.index("const double contact = traverse.enabled")
    b = fixture.index("    const long current", a)
    fixture = fixture[:a] + 'const double contact = truthUm / stepUm;\n' + fixture[b:]
    fixture = replace_once(fixture, "publishedCells[x][y] = true;", """
            assert(peakAt[x-2][y-2] > 0 && plant.force() == 0 && plant.actualZ() > plant.surface());
            assert(plant.actualZ() == Printer::zMotion.position * stepUm);
            publishedCells[x][y] = true;""")
    fixture = replace_once(fixture, 'namespace EEPROM {', 'inline int constrain(uint8_t v, int lo, int hi) {return std::min(hi, std::max(lo, int(v)));}\nnamespace EEPROM {')
    twi = harness[harness.index("TwiTransfer* TwiTransfer::active_"):harness.index("void updateDigitCompensation")]
    fixture = replace_once(fixture, "namespace EEPROM {", twi + "\nnamespace EEPROM {")
    gauge = (root / "Repetier/StrainGauge.cpp").read_text()
    (work / "gauge.inc").write_text(gauge[gauge.index("namespace {"):])
    main = Path(__file__).with_name("hbs-main.inc").read_text()
    (work / "hbs-model.cpp").write_text(fixture + main)
    # Use identical source extraction as the existing caller test and compile
    # the composite host translation unit. No production source is rewritten.
    program = (root / "tests/heat-bed-scan.py").read_text()
    a = program.index('        (build / "heat-bed-scan-firmware.inc")')
    b = program.index('        executable = build / "scan"')
    import textwrap
    source = (root / "Repetier/HeatBedScan.cpp").read_text()
    probe = (root / "Repetier/ScanProbe.cpp").read_text()
    mesh = (root / "Repetier/BedMesh.cpp").read_text()
    storage = (root / "Repetier/BedMeshStorage.h").read_text()
    scope = dict(build=work, source=source, start=source.index("constexpr int heatBedScanDelayMs"),
                 probe=probe, mesh=mesh, storage=storage)
    exec(textwrap.dedent(program[a:b]), scope)
    binary = work / "hbs-model"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-DNUM_EXTRUDER=2",
                    "-I", str(root / "tests"), "-I", str(root / "Repetier"),
                    str(work / "hbs-model.cpp"), "-o", str(binary)], check=True)
    return binary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as t:
        binary = build(args.source, Path(t))
        rows = []
        for amp, seed in [(0, 7)] + [(a, seed) for a in (1,4,5,6,7,8) for seed in (7,11,23,47)]:
            p = subprocess.run([binary, str(amp), str(seed)], capture_output=True, text=True, timeout=60)
            if p.returncode:
                raise RuntimeError((amp, seed, p.stderr))
            row = json.loads(p.stdout)
            assert len(row["published"]) == row["published_count"]
            if row["saved"]:
                assert row["published_count"] == 100 and len(row["stored"]) == 100 and not row["abort"]
                assert row["stored"] == row["published"]
            else:
                assert not row["stored"] and (bool(row["abort"]) != bool(row["observation_timeout"]))
            if amp in (0,1):
                assert row["saved"]
            truth_um = -499.609375
            step_um = 1000 / 1280
            errors = [mark * step_um - truth_um for _, _, mark in row["stored"]]
            row["stored_node_error_um"] = None if not errors else {
                "minimum": min(errors), "maximum": max(errors),
                "peak_to_valley": max(errors) - min(errors),
                "maximum_absolute": max(abs(e) for e in errors)}
            rows.append(row)
        inputs = ("Repetier/HeatBedScan.cpp", "Repetier/ScanProbe.cpp", "Repetier/ScanProbe.h",
                  "Repetier/StrainGauge.cpp", "Repetier/StrainGauge.h", "Repetier/PressureMeasurement.h",
                  "Repetier/ScanApproachBudget.h", "Repetier/ScanSettings.h", "Repetier/CalibrationScan.h",
                  "Repetier/TwiTransfer.h", "Repetier/DiagnosticHistory.h", "Repetier/BedMesh.cpp",
                  "Repetier/BedMesh.h", "Repetier/BedMeshState.h", "Repetier/BedMeshStorage.h",
                  "tests/heat-bed-scan.py", "tests/heat-bed-scan.cpp", "tests/scan-beta-dynamics.cpp",
                  "tests/scan-dynamic-plant.h", "tests/scan-traverse-plant.h", "tests/scan-strain-gauge.h")
        print([(r["amplitude"],r["published_count"],r["saved"],r["retry_homes"],r["abort"]) for r in rows])
        result = {"reference_source_sha":"253946cad3ac1bcfe1149e3fa0440342307dfd32",
                  "source_sha256":{p:hashlib.sha256((args.source/p).read_bytes()).hexdigest() for p in inputs},
                  "rows":rows}
        args.output.write_text(json.dumps(result, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    main()
