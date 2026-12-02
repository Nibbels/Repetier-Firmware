"""Run the firmware's Z-offset scan against deterministic probe and EEPROM inputs."""

import os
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
            + storage[storage.index("uint8_t WorkingBedMesh::storedMaxIndex("):storage.index("#endif")]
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
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I", str(build), "-I", str(firmware), str(tests / "z-offset-scan.cpp"), "-o", str(executable),
        ], check=True)
        for scenario in (
            "xy-refused", "xy-truncated", "normal", "retry", "missing-mesh", "level",
            "plane-math", "level-tilt", "level-outlier", "level-cancel", "level-tiny", "tiny-mesh", "cancel-during-home",
            "stop-during-home", "disconnected", "overload", "busy-admission", "no-interior", "weighted",
        ):
            subprocess.run([str(executable), scenario], check=True, timeout=10)


if __name__ == "__main__":
    main()
