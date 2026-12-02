"""Run the firmware's Z-offset scan against deterministic probe and EEPROM inputs."""

import itertools
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    source = (firmware / "ZOffsetScan.cpp").read_text(encoding="utf-8")
    probe = (firmware / "ScanProbe.cpp").read_text(encoding="utf-8")
    mesh = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
    storage = (firmware / "BedMeshStorage.h").read_text(encoding="utf-8")
    start = source.rindex("namespace {", 0, source.index("class ZOffsetScan"))
    end = source.index("\nvoid startZOScan(", start)
    with TemporaryDirectory(prefix="rfx-z-offset-scan-") as temp:
        build = Path(temp)
        (build / "z-offset-scan-firmware.inc").write_text(source[start:end], encoding="utf-8")
        (build / "zos-command-firmware.inc").write_text(
            source[end:source.index("bool Calibration::zOffsetScanRunning()", end)]
            + source[source.index("namespace GCodeCommands {", end):], encoding="utf-8",
        )
        (build / "scan-pressure-firmware.inc").write_text(
            '#include "ScanProbe.h"\n'
            + probe[probe.index("namespace Calibration {"):probe.index("void showAbortScanReason(")]
            + "} // namespace Calibration\n",
            encoding="utf-8",
        )
        mesh_sections = (
            ("void clearWorking()", "bool invalidateAllStored("),
            ("bool reloadActive()", "void beginScanGrid()"),
            ("uint8_t maxIndex(", "char prepareWorking()"),
            ("void report(char format)", "bool applyThermalOffset("),
            ("ZOffsetResult applyZOffset(", "} // namespace BedMesh"),
        )
        (build / "bed-mesh-scan-firmware.inc").write_text(
            mesh[mesh.index("void WorkingBedMesh::clearWorking()"):mesh.index('#include "BedMeshGrid.h"')]
            + storage[storage.index("bool WorkingBedMesh::reload("):storage.index("void WorkingBedMesh::restoreAtStartup(")]
            + mesh[mesh.index("BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset("):mesh.index('#include "BedMeshCommands.h"')]
            + mesh[mesh.index("bool bedMeshAvailable()"):mesh.index("\n", mesh.index("bool bedMeshAvailable()"))]
            + "\n"
            + "namespace BedMesh {\n"
            + "\n".join(mesh[mesh.index(first):mesh.index(last, mesh.index(first))]
                        for first, last in mesh_sections)
            + "\n} // namespace BedMesh\n",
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
            "-I", str(build), "-I", str(firmware), str(tests / "z-offset-scan.cpp"), "-o",
        ]
        subprocess.run([*compile_replay, str(executable)], check=True)
        for scenario in (
            "gcode-admission", "budget-math", "budget-preload-positive", "budget-preload-negative", "budget-ceiling", "budget-ceiling-negative", "xy-refused", "xy-truncated", "normal", "retry", "missing-mesh", "tiny-mesh", "cancel-during-home",
            "stop-during-home", "disconnected", "overload", "busy-admission", "no-interior",
        ):
            subprocess.run([str(executable), scenario], check=True, timeout=10)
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
        # Compare only the coarse-release reserve, using the same actual
        # source and ADC state machines. No alternative production path.
        budget = (firmware / "ScanApproachBudget.h").read_text(encoding="utf-8")
        marker = "constexpr int32_t coarseReleaseDigitReserve = 128;"
        assert budget.count(marker) == 1
        reference_probe = build / "ScanProbe.h"
        reference_budget = build / "ScanApproachBudget.h"
        reference = build / "release-reserve-512"
        try:
            reference_probe.write_text((firmware / "ScanProbe.h").read_text(encoding="utf-8"), encoding="utf-8")
            reference_budget.write_text(budget.replace(marker, "constexpr int32_t coarseReleaseDigitReserve = 512;"), encoding="utf-8")
            subprocess.run([*compile_replay[:-2], str(tests / "scan-point-reuse.cpp"), "-o", str(reference)], check=True)
        finally:
            reference_probe.unlink(missing_ok=True)
            reference_budget.unlink(missing_ok=True)
        gain = []
        slopes = ((32768, 32768), (65536, 65536), (98304, 98304), (131072, 131072),
                  (32768, 131072), (65536, 131072))
        for mode, retreat, (slope1, slope2), polarity, settle in itertools.product(
                (0, 1), (128, 256), slopes, (-1, 1), (100, 180)):
            args = list(map(str, (mode, retreat, slope1, slope2, polarity, 3 if settle == 180 else 0, settle)))
            outputs = [subprocess.check_output([str(exe), *args], text=True, timeout=10)
                       for exe in (reference, reuse)]
            # Compare every point, not just extrema or success counts.
            assert outputs[0].splitlines()[0] == outputs[1].splitlines()[0], args
            times = [int(re.search(r"elapsed_ms=(\d+)", output)[1]) for output in outputs]
            assert times[1] < times[0], (args, times)
            gain.append(times[0] - times[1])
        print(f"Coarse-release reserve: {len(gain)} x 100 identical points; "
              f"simulated gain {min(gain)}..{max(gain)} ms, mean {sum(gain)/len(gain):.1f} ms")
        # Identical fixture and simulated ADC speed; only conversion start
        # scheduling differs. Keep the existing fresh-sample assertions.
        results = []
        for scenario in ("timing-free", "timing-sync"):
            output = subprocess.check_output([str(executable), scenario], text=True, timeout=10)
            print(output.strip())
            results.append(int(re.search(r"ticks=(\d+)", output)[1]))
        assert results[1] < results[0], results
        # Same physical slope, contact position, synchronized ADC and final
        # mesh. Compare 24-step (18.75 um) reference cap to the new budget.
        physical = []
        for scenario in ("budget-physical-reference", "budget-physical"):
            output = subprocess.check_output([str(executable), scenario], text=True, timeout=10)
            print(output.strip())
            physical.append(int(re.search(r"ticks=(\d+)", output)[1]))
        assert physical[1] < physical[0], physical

        # Test-only fixed-increment reference: all inputs, approach budget,
        # ADC timing, final fine release and travel guards are identical.
        fragment = build / "scan-pressure-firmware.inc"
        source = fragment.read_text(encoding="utf-8")
        marker = "long(coarseReleaseStep(Printer::stepsPerMm(Z_AXIS), digits, idleDigits_))"
        assert source.count(marker) == 1
        fragment.write_text(source.replace(marker, "step"), encoding="utf-8")
        reference = build / "fixed-release"
        subprocess.run([*compile_replay, str(reference)], check=True)
        for scenario in ("budget-physical", "budget-soft"):
            measurements = []
            for implementation in (reference, executable):
                output = subprocess.check_output([str(implementation), scenario], text=True, timeout=10)
                print(implementation.name, output.strip())
                measurements.append(tuple(int(re.search(key + r"=(\d+)", output)[1])
                                          for key in ("ticks", "loadedReleaseMoves")))
            assert measurements[1][0] < measurements[0][0], measurements
            assert measurements[1][1] < measurements[0][1], measurements

        # Compare actual post-motion settling with the old extra delay
        # after contact conversion. Keep the final measured mesh identical.
        marker = "            scanPressure.afterStep(digits, remaining, true);"
        assert source.count(marker) == 1
        fragment.write_text(source.replace(marker, "            (void)remaining;"), encoding="utf-8")
        reference = build / "contact-resettle"
        subprocess.run([*compile_replay, str(reference)], check=True)
        for scenario in ("budget-physical", "budget-soft", "budget-long-settle", "budget-preload-negative"):
            measurements = []
            for implementation in (reference, executable):
                output = subprocess.check_output([str(implementation), scenario], text=True, timeout=10)
                print(implementation.name, output.strip())
                measurements.append(tuple(int(re.search(key + r"=(\d+)", output)[1])
                                          for key in ("ticks", "conversions", "loadedReleaseMoves")))
            assert measurements[1][0] <= measurements[0][0], measurements
            assert measurements[1][1] <= measurements[0][1], measurements
            assert measurements[1][2] == measurements[0][2], measurements
            if scenario == "budget-physical":
                assert measurements[1][0] < measurements[0][0], measurements

        # Compare arming immediately after each completed coarse move to
        # arming on the next scan tick. All movement and settle limits remain.
        marker = "        scanPressure.afterStep(digits, probeSettings().fastStepDelayMs, true);"
        assert source.count(marker) == 1
        fragment.write_text(source.replace(marker, ""), encoding="utf-8")
        reference = build / "delayed-coarse-arm"
        subprocess.run([*compile_replay, str(reference)], check=True)
        for scenario in ("budget-physical", "budget-soft", "budget-preload-negative", "budget-long-settle"):
            measurements = []
            for implementation in (reference, executable):
                output = subprocess.check_output([str(implementation), scenario], text=True, timeout=10)
                print(implementation.name, output.strip())
                measurements.append(tuple(int(re.search(key + r"=(\d+)", output)[1])
                                          for key in ("ticks", "conversions", "loadedReleaseMoves")))
            assert measurements[1][0] <= measurements[0][0], measurements
            assert measurements[1][1] <= measurements[0][1], measurements
            assert measurements[1][2] == measurements[0][2], measurements
            if scenario == "budget-physical":
                assert measurements[1][0] < measurements[0][0], measurements

        # Reproduce the former extra measurement at slow-settled phase
        # boundaries, without adding a selector or alternate firmware path.
        reference_source = source
        for phase in ("ApproachFine", "ReleaseFine"):
            marker = "        pointPhase_ = PointPhase::" + phase + ";"
            assert reference_source.count(marker) == 1
            reference_source = reference_source.replace(marker, marker + "\n        return ProbeProgress::Pending;")
        fragment.write_text(reference_source, encoding="utf-8")
        reference = build / "phase-resample"
        subprocess.run([*compile_replay, str(reference)], check=True)
        for scenario in ("budget-physical", "budget-soft", "budget-preload-negative", "tiny-mesh"):
            measurements = []
            for implementation in (reference, executable):
                output = subprocess.check_output([str(implementation), scenario], text=True, timeout=10)
                print(implementation.name, output.strip())
                measurements.append(tuple(int(re.search(key + r"=(\d+)", output)[1])
                                          for key in ("ticks", "conversions", "loadedReleaseMoves")))
            assert measurements[1][0] < measurements[0][0], measurements
            assert measurements[1][1] < measurements[0][1], measurements
            assert measurements[1][2] == measurements[0][2], measurements


if __name__ == "__main__":
    main()
