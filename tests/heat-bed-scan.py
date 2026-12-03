"""Replay the bed scan against a small simulated mesh and a test clock."""

import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    source = (firmware / "HeatBedScan.cpp").read_text(encoding="utf-8")
    probe = (firmware / "ScanProbe.cpp").read_text(encoding="utf-8")
    mesh = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
    storage = (firmware / "BedMeshStorage.h").read_text(encoding="utf-8")
    start = source.index("static void showHeatingCountdown(")
    end = source.index("\nbool heatBedScanRunning(", start)
    with TemporaryDirectory(prefix="rfx-bed-scan-") as temp:
        build = Path(temp)
        (build / "heat-bed-scan-firmware.inc").write_text(source[start:end], encoding="utf-8")
        (build / "scan-pressure-firmware.inc").write_text(
            '#include "ScanProbe.h"\n'
            + probe[probe.index("namespace Calibration {"):probe.index("void showAbortScanReason(")]
            + "} // namespace Calibration\n",
            encoding="utf-8",
        )
        mesh_sections = (
            ("void clearWorking()", "bool invalidateAllStored("),
            ("bool reloadActive()", "short entry("),
            ("short entry(", "char prepareWorking()"),
            ("char prepareWorking()", "ZOffsetResult applyZOffset("),
        )
        (build / "bed-mesh-scan-firmware.inc").write_text(
            mesh[mesh.index("void WorkingBedMesh::clearWorking()"):mesh.index('#include "BedMeshGrid.h"')]
            + storage[storage.index("bool WorkingBedMesh::reload("):storage.index("void WorkingBedMesh::restoreAtStartup(")]
            + storage[storage.index("bool WorkingBedMesh::saveScannedGrid("):storage.index("bool WorkingBedMesh::writeSlotSelection(")]
            + "namespace BedMesh {\n"
            + "\n".join(mesh[mesh.index(first):mesh.index(last, mesh.index(first))]
                        for first, last in mesh_sections)
            + "\n} // namespace BedMesh\n",
            encoding="utf-8",
        )
        executable = build / "scan"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I", str(build), "-I", str(firmware), str(tests / "heat-bed-scan.cpp"), "-o", str(executable),
        ], check=True)
        if sys.argv[1:] == ["--traverse"]:
            for shape in ("flat", "rising", "falling", "saddle", "ridge"):
                for lift in ("100um", "200um"):
                    subprocess.run([executable, f"traverse-{shape}-{lift}", "timed"], check=True)
            subprocess.run([executable, "traverse-partial", "timed"], check=True)
            return
        for scenario in (
            "xy-refused", "xy-truncated", "standard", "pla", "abs", "retry", "final-noise", "defer-recovered", "defer-persistent", "defer-grid100", "defer-idle-range", "defer-overload", "defer-disconnected", "defer-xy-fault",
            "cancel", "disconnected", "overload",
            "overload-and-cancel", "stop-mid-grid", "invalid-grid", "save-failed", "busy-admission",
            "bed-cutoff", "bed-target-rejected", "bed-target-changed", "countdown", "thermal-overflow",
        ):
            subprocess.run([str(executable), scenario], check=True, timeout=10)

        # Same actual HBS state machine and 10-ms mock service interval.
        # Compare the first-pass policy only, not hardware elapsed time.
        fragment = build / "scan-pressure-firmware.inc"
        candidate = fragment.read_text(encoding="utf-8")
        new_policy = "        // Each averaging call already retries five complete windows.\n        // Allow one further attempt on a fresh first-pass cell; defer\n        // persistent instability sooner without reducing recovery budgets.\n        if (deferUnstable && result == PressureResult::Unstable &&\n            scanSession.retriesRemaining() < heatBedScanRetries)\n            return ProbeProgress::Deferred;\n        if (scanSession.consumeRetry())\n            return ProbeProgress::Pending;"
        old_policy = "        if (scanSession.consumeRetry())\n            return ProbeProgress::Pending;\n        if (deferUnstable && result == PressureResult::Unstable)\n            return ProbeProgress::Deferred;"
        assert candidate.count(new_policy) == 1
        fragment.write_text(candidate.replace(new_policy, old_policy), encoding="utf-8")
        reference = build / "full-first-pass-retries"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I", str(build), "-I", str(firmware), str(tests / "heat-bed-scan.cpp"), "-o", str(reference),
        ], check=True)
        for scenario in ("standard", "retry", "defer-recovered", "defer-persistent", "defer-grid100"):
            ticks = []
            for implementation in (reference, executable):
                result = subprocess.check_output([str(implementation), scenario, "timed"], text=True, timeout=10)
                print(implementation.name, result.strip())
                ticks.append(int(re.search(r"(\d+) ticks", result)[1]))
            if scenario in ("standard", "retry"):
                assert ticks[1] == ticks[0], (scenario, ticks)
            else:
                assert ticks[1] < ticks[0], (scenario, ticks)

        # Isolate the first-approach handoff from the retry policy.
        marker = "    pointPhase_ = PointPhase::FirstApproach;"
        assert candidate.count(marker) == 1
        fragment.write_text(candidate.replace(marker, "    pointPhase_ = PointPhase::ApproachCoarse;"), encoding="utf-8")
        reference = build / "new-conversion-before-first-approach"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I", str(build), "-I", str(firmware), str(tests / "heat-bed-scan.cpp"), "-o", str(reference),
        ], check=True)
        for scenario in ("standard", "retry", "defer-recovered", "defer-grid100"):
            ticks = []
            for implementation in (reference, executable):
                result = subprocess.check_output([str(implementation), scenario, "timed"], text=True, timeout=10)
                print(implementation.name, result.strip())
                ticks.append(int(re.search(r"(\d+) ticks", result)[1]))
            assert ticks[1] < ticks[0], (scenario, ticks)


        # Isolate ADC alignment of the unloaded local-zero window.
        marker = "    synchronize_ = unloadedBaseline;"
        assert candidate.count(marker) == 1
        fragment.write_text(candidate.replace(marker, "    synchronize_ = false;"), encoding="utf-8")
        reference = build / "free-baseline"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I", str(build), "-I", str(firmware), str(tests / "heat-bed-scan.cpp"), "-o", str(reference),
        ], check=True)
        for scenario in ("standard", "retry", "defer-recovered", "defer-grid100", "final-noise"):
            ticks = []
            for implementation in (reference, executable):
                result = subprocess.check_output([str(implementation), scenario, "timed"], text=True, timeout=10)
                print(implementation.name, result.strip())
                ticks.append(int(re.search(r"(\d+) ticks", result)[1]))
            assert ticks[1] < ticks[0], (scenario, ticks)


if __name__ == "__main__":
    main()
