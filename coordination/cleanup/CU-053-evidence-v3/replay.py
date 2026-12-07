#!/usr/bin/env python3
"""Archived isolated proposal replay. No production edit or AVR qualification."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import subprocess

HERE=Path(__file__).resolve().parent
EXPECTED={
    "MachineInactivity.proposed.h":"7c5d07c6f8678d8a0db9b9498ad238196223d0f1",
    "standby.proposed.inc":"e9e6ce8639d004cc278eea7d0088d187ca78dda6",
    "m84.proposed.inc":"06664ecd4afbb94da9344b2e68ce971a7b36374a",
    "storage.proposed.inc":"892921a77d577668fd653ed5a9c113a5de75367c",
    "replay.cpp":"19433ec975a2a061c07d8b8905d3f39dda1d2c2d",
}
def main():
    for name,expected in EXPECTED.items():
        data=(HERE/name).read_bytes()
        assert hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()==expected,name
    with TemporaryDirectory(prefix="cu053-v3-") as tmp:
        exe=Path(tmp)/"replay"
        for tools in (1,2):
            subprocess.run([os.environ.get("CXX","c++"),f"-DNUM_EXTRUDER={tools}",
                "-std=c++11","-O2","-Wall","-Wextra","-Werror",
                "-fsanitize=undefined","-fno-sanitize-recover=all",
                str(HERE/"replay.cpp"),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)

if __name__=="__main__":
    main()
