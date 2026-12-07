"""Replay the bed scan against a small simulated mesh and a test clock."""

import os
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
    grid = (firmware / "BedMeshGrid.h").read_text(encoding="utf-8")
    start = source.rindex("namespace {", 0, source.index("class HeatBedScan"))
    with TemporaryDirectory(prefix="rfx-bed-scan-") as temp:
        build = Path(temp)
        (build / "heat-bed-scan-firmware.inc").write_text(source[start:], encoding="utf-8")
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
            ("bool reloadActive()", "short entry("),
            ("short entry(", "char prepareWorking()"),
            ("char prepareWorking()", "ZOffsetResult applyZOffset("),
        )
        (build / "bed-mesh-scan-firmware.inc").write_text(
            mesh[mesh.index("void WorkingBedMesh::clearWorking()"):mesh.index('#include "BedMeshGrid.h"')]
            + grid[grid.index("void WorkingBedMesh::normalizeRawGrid()"):grid.index("bool WorkingBedMesh::shiftFits(")]
            + storage[storage.index("bool WorkingBedMesh::reload("):storage.index("void WorkingBedMesh::prepareForUse(")]
            + storage[storage.index("bool WorkingBedMesh::saveScannedGrid("):storage.index("bool WorkingBedMesh::writeSlotSelection(")]
            + "namespace BedMesh {\n"
            + "\n".join(mesh[mesh.index(first):mesh.index(last, mesh.index(first))]
                        for first, last in mesh_sections)
            + "\n} // namespace BedMesh\n",
            encoding="utf-8",
        )
        executable = build / "scan"
        compiler = [
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I", str(build), "-I", str(firmware), str(tests / "heat-bed-scan.cpp"),
        ]
        subprocess.run([*compiler, "-DNUM_EXTRUDER=2", "-o", str(executable)], check=True)
        def replay_traverse():
            for shape in ("flat", "rising", "falling", "saddle", "ridge"):
                for lift in ("100um", "200um"):
                    subprocess.run([executable, f"traverse-{shape}-{lift}", "timed"], check=True)
            subprocess.run([executable, "traverse-partial", "timed"], check=True)

        if sys.argv[1:] == ["--traverse"]:
            replay_traverse()
            return
        for scenario in (
            "xy-refused", "xy-truncated", "cold", "heated", "targets-changed", "retry", "final-noise", "defer-recovered", "defer-persistent", "defer-grid100", "defer-idle-range", "defer-overload", "defer-disconnected", "defer-xy-fault",
            *(f"bad-reference-{fault}" for fault in ("scan", "motor", "nominal", "switch", "cmp", "correction", "refused")),
            "thermal-save", "slot-off", "cancel-final-with-mesh", "motor-off-final-with-mesh", "cancel", "cancel-with-mesh", "disconnected", "overload",
            "overload-and-cancel", "stop-mid-grid", "invalid-grid", "invalid-grid-with-mesh", "save-failed", "save-failed-with-mesh", "busy-admission", "wrong-tool",
            "drift-relaxes", "drift-timeout", "drift-cancel", "drift-raw-spike", "clearance-overload", "coarse-z-refused",
        ):
            subprocess.run([str(executable), scenario], check=True, timeout=10)

        single = build / "scan-single"
        subprocess.run([*compiler, "-DNUM_EXTRUDER=1", "-o", str(single)], check=True)
        subprocess.run([single, "heated"], check=True, timeout=10)

        # Canonical host discovery invokes this file without arguments.
        # Retain geometry/partial-clearance gates in that normal invocation.
        replay_traverse()

        # Retired source-mutating timing experiments are archived at:
        # https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/tests/heat-bed-scan.py
        # Those experiments compared old window/phase implementations. The
        # beta has one withdrawal/fitting path; its active gate exercises
        # behavior and safety without rebuilding removed runtime variants.


if __name__ == "__main__":
    main()
