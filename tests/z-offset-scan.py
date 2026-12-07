"""Run the firmware's Z-offset scan against deterministic probe and EEPROM inputs."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import sys

# CI verifies that the source checkout is unchanged after host replay.
sys.dont_write_bytecode = True
from scan_settings_variant import variant_headers


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    source = (firmware / "ZOffsetScan.cpp").read_text(encoding="utf-8")
    probe = (firmware / "ScanProbe.cpp").read_text(encoding="utf-8")
    mesh = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
    grid = (firmware / "BedMeshGrid.h").read_text(encoding="utf-8")
    storage = (firmware / "BedMeshStorage.h").read_text(encoding="utf-8")
    start = source.rindex("namespace {", 0, source.index("class ZOffsetScan"))
    end = source.index("\nvoid startZOScan(", start)
    with TemporaryDirectory(prefix="rfx-z-offset-scan-") as temp:
        build = Path(temp)
        (build / "z-offset-scan-firmware.inc").write_text(source[start:end], encoding="utf-8")
        (build / "zos-command-firmware.inc").write_text(
            source[end:source.index("ZOffsetScanPoint zOffsetScanPoint()", end)]
            + source[source.index("namespace GCodeCommands {", end):], encoding="utf-8",
        )
        eeprom = (firmware / "EepromZoneRuntime.cpp").read_text(encoding="utf-8")
        (build / "zos-store-point-firmware.inc").write_text(
            eeprom[eeprom.index("void EEPROM::storeScanPoint("):eeprom.index("void EEPROM::storeFanDivisor(")],
            encoding="utf-8",
        )
        commands = (firmware / "GCodeCommands.cpp").read_text(encoding="utf-8")
        scan_cases = commands[commands.index("    case 3900:"):commands.index("    case 3902:")]
        (build / "zos-host-dispatch-firmware.inc").write_text(
            "namespace GCodeCommands {\nvoid dispatchMachine(GCode* com) {\n    switch (com->M) {\n"
            + scan_cases
            + "    default: assert(false);\n    }\n}\n}\n"
            + commands[commands.index("void Commands::executeGCode("):],
            encoding="utf-8",
        )
        (build / "scan-pressure-firmware.inc").write_text(
            '#include "ScanProbe.h"\n'
            + probe[probe.index("namespace Calibration {"):probe.index("void showAbortScanReason(")]
            + "} // namespace Calibration\n",
            encoding="utf-8",
        )
        (build / "scan-home-firmware.inc").write_text(
            "namespace Calibration {\n" + probe[probe.index("bool homeAndLiftForScan("):probe.index("} // namespace Calibration", probe.index("bool homeAndLiftForScan("))] + "}\n",
            encoding="utf-8",
        )
        mesh_sections = (
            ("void clearWorking()", "bool invalidateAllStored("),
            ("bool reloadActive()", "void beginScanGrid()"),
            ("uint8_t maxIndex(", "char prepareWorking()"),
            ("bool saveScannedGrid()", "ZOffsetResult applyZOffset("),
            ("ZOffsetResult applyZOffset(", "} // namespace BedMesh"),
        )
        (build / "bed-mesh-scan-firmware.inc").write_text(
            mesh[mesh.index("void WorkingBedMesh::clearWorking()"):mesh.index('#include "BedMeshGrid.h"')]
            + storage[storage.index("bool WorkingBedMesh::reload("):storage.index("void WorkingBedMesh::prepareForUse(")]
            + grid[grid.index("void WorkingBedMesh::normalizeRawGrid()"):]
            + storage[storage.index("bool WorkingBedMesh::saveScannedGrid("):storage.index("bool WorkingBedMesh::writeSlotSelection(")]
            + mesh[mesh.index("BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset("):mesh.index('#include "BedMeshCommands.h"')]
            + mesh[mesh.index("bool bedMeshAvailable()"):mesh.index("\n", mesh.index("bool bedMeshAvailable()"))]
            + "\n"
            + "namespace BedMesh {\n"
            + "\n".join(mesh[mesh.index(first):mesh.index(last, mesh.index(first))]
                        for first, last in mesh_sections)
            + "\n} // namespace BedMesh\n",
            encoding="utf-8",
        )
        hbs = (firmware / "HeatBedScan.cpp").read_text(encoding="utf-8")
        hbs_start = hbs.index("void startHeatBedScan()")
        (build / "hbs-admission-firmware.inc").write_text(
            hbs[hbs_start:hbs.index("void Calibration::tickHeatBedScan()", hbs_start)],
            encoding="utf-8",
        )
        runtime = (firmware / "RF.cpp").read_text(encoding="utf-8")
        (build / "scan-dispatch-firmware.inc").write_text(
            runtime[runtime.index("bool isAnyScanRunning("):runtime.index("void handleStartStandby(")],
            encoding="utf-8",
        )
        executable = build / "scan"
        compile_replay = [
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=float-cast-overflow", "-fno-sanitize-recover=float-cast-overflow",
            "-I", str(build), "-I", str(firmware), str(tests / "z-offset-scan.cpp"), "-o",
        ]
        subprocess.run([*compile_replay, str(executable)], check=True)
        scenarios = (
            "eeprom-admission", "gcode-admission", "scan-point-invalid-x", "scan-point-invalid-y",
            "scan-point-valid", "budget-math",
            "budget-preload-positive", "budget-preload-negative", "budget-ceiling", "budget-ceiling-negative", "xy-refused", "xy-truncated", "normal", "retry", "missing-mesh", "tiny-mesh", "cancel-during-home",
            *(f"bad-reference-{fault}" for fault in ("scan", "motor", "nominal", "switch", "cmp", "correction", "refused")),
            "thermal-save", "slot-off", "unchanged", "zero-learning", "cancel-final", "stop-final", "motor-off-final", "save-failed",
            "stop-during-home", "disconnected", "overload", "busy-admission", "no-interior",
            "drift-relaxes", "drift-timeout", "drift-cancel", "drift-raw-spike", "clearance-overload",
        )
        for scenario in scenarios:
            subprocess.run([str(executable), scenario], check=True, timeout=10)
        print('ZOS: stored shape survives cancel and lost homing; verified save once after final retreat, unchanged and Off write zero; emergency suppresses success.')
        print("Switch reference: nonzero old ledgers, six rejected post-home faults, homing refusal, exact counted first lift.")
        # Repeated use of the shared probe and real ADC acquisition state machine.
        gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
        (build / "gauge.inc").write_text(gauge[gauge.index("namespace {"):], encoding="utf-8")
        (build / "probe.inc").write_text(
            probe[probe.index("namespace Calibration {"):probe.index("// Scan phases own")] + "\n}\n",
            encoding="utf-8",
        )
        reuse = build / "point-reuse"
        subprocess.run([*compile_replay[:-2], str(tests / "scan-point-reuse.cpp"), "-o", str(reuse)],
                       check=True)
        for mode in ("0", "1"):
            subprocess.run([str(reuse), mode], check=True, timeout=10)
        # Retired source-mutating fine-path/reserve/timing experiments:
        # https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/tests/z-offset-scan.py
        # The beta retains one actual implementation. Keep representative
        # stiffness, settling and acquisition cases with their physical and
        # freshness assertions, rather than a speed comparison to dead code.
        physical_cases = ("timing-free", "timing-sync", "budget-physical", "budget-soft")
        for scenario in physical_cases:
            subprocess.run([str(executable), scenario], check=True, timeout=10)

        # Preserve the former two-reading integration policy as an explicit
        # alternative, including all its old safety/physical assertions.
        alternate = variant_headers(firmware, build / "two-readings", pressureReadCount=2)
        variant_compile = [str(alternate) if arg == str(firmware) else arg
                           for arg in compile_replay]
        subprocess.run([*variant_compile, str(executable)], check=True)
        for scenario in (*scenarios, *physical_cases):
            subprocess.run([str(executable), scenario], check=True, timeout=10)

        # Preserve the old 180-ms settling stress case, with its original
        # two-reading policy. All production runs above use the real header.
        alternate = variant_headers(firmware, build / "long-settle",
                                    pressureReadCount=2, slowStepDelayMs=180)
        variant_compile = [str(alternate) if arg == str(firmware) else arg
                           for arg in compile_replay]
        subprocess.run([*variant_compile, str(executable)], check=True)
        subprocess.run([str(executable), "budget-long-settle"], check=True, timeout=10)


if __name__ == "__main__":
    main()
