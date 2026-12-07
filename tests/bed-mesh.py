"""Replay bed mesh storage, preparation and interpolation with simulated EEPROM."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def write_firmware(build, firmware):
    source = (firmware / "BedMesh.cpp").read_text(encoding="utf-8")
    eeprom = (firmware / "ExternalEeprom.cpp").read_text(encoding="utf-8")
    sections = (
        ("void WorkingBedMesh::clearWorking()", '#include "BedMeshGrid.h"'),
        ("BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(", '#include "BedMeshCommands.h"'),
    )
    (build / "bed-mesh-firmware.inc").write_text(
        eeprom[eeprom.index("namespace ExternalEeprom {"):] +
        '\n#include "BedMeshState.h"\n#include "BedMeshInterpolation.h"\n'
        'namespace { WorkingBedMesh workingMesh; }\n'
        + '\n'.join(source[source.index(start):source.index(end, source.index(start))]
                    for start, end in sections)
        + '\n#include "BedMeshGrid.h"\n#include "BedMeshProfileGrid.h"\n#include "BedMeshStorage.h"\n'
        + '#include "BedMeshDiagnostics.h"\n#include "BedMeshCommands.h"\n',
        encoding="utf-8")


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-bed-mesh-") as directory:
        build = Path(directory)
        write_firmware(build, firmware)
        executable = build / "bed-mesh"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
            "-DMESH_ZONE_CUTS", "-DMOTHERBOARD=DEVICE_TYPE_RF1000", "-I", str(firmware), "-I", str(build),
            str(tests / "bed-mesh.cpp"), str(tests / "bed-mesh-offset-store.cpp"), "-o", str(executable),
        ], check=True)
        subprocess.run([str(executable)], check=True, timeout=10)
        for name in ("bed-mesh-profile", "bed-mesh-profile-store"):
            profile = build / name
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
                "-I", str(firmware), str(tests / f"{name}.cpp"), "-o", str(profile),
            ], check=True)
            subprocess.run([str(profile)], check=True, timeout=10)


if __name__ == "__main__":
    main()
