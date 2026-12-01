"""Replay bed mesh storage, preparation and interpolation with simulated EEPROM."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    source = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
    eeprom = (firmware / "ExternalEeprom.cpp").read_text(encoding="utf-8")
    commands = (firmware / "BedMeshCommands.h").read_text(encoding="utf-8")
    sections = (
        ("static __attribute__((noinline)) void discardMeshOffsetTransfer()", "long getZMeshDepth_CurrentXY("),
        ("void WorkingBedMesh::clearWorking()", '#include "BedMeshGrid.h"'),
        ("void WorkingBedMesh::finishZOffset()", '#include "BedMeshCommands.h"'),
    )
    with TemporaryDirectory(prefix="rfx-bed-mesh-") as directory:
        build = Path(directory)
        (build / "bed-mesh-firmware.inc").write_text(
            eeprom[eeprom.index("namespace ExternalEeprom {"):] +
            '\n#include "BedMeshState.h"\n#include "BedMeshInterpolation.h"\n'
            'namespace { WorkingBedMesh workingMesh; }\n'
            + '\n'.join(source[source.index(start):source.index(end, source.index(start))]
                        for start, end in sections)
            + '\n#include "BedMeshGrid.h"\n#include "BedMeshStorage.h"\n'
            + "namespace GCodeCommands { namespace Calibration {\n"
            + commands[commands.index("void adjustBedMesh("):commands.index("#endif")],
            encoding="utf-8")
        executable = build / "bed-mesh"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
            "-I", str(firmware), "-I", str(build), str(tests / "bed-mesh.cpp"), "-o", str(executable),
        ], check=True)
        subprocess.run([str(executable)], check=True, timeout=10)


if __name__ == "__main__":
    main()
