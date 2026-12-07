#!/usr/bin/env python3
"""Archived CU-053 prework: exact pinned predecessor and isolated candidate, not linked proof."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BASE="f2edf50b097549c4cf5dc5afb14669c7a85ef244"
def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def main():
    old=subprocess.check_output(["git","-C",str(ROOT),"show",BASE+":Repetier/MachineInactivity.h"])
    assert git_blob(old)=="033e4a57ab8bd4b1b2c8b4cb6fa31348bffcfeda"
    with TemporaryDirectory(prefix="cu053-domain-") as tmp:
        d=Path(tmp)
        (d/"MachineInactivity-old.h").write_bytes(old)
        with (d/"MachineInactivity-candidate.h").open("wb") as out:
            subprocess.run(["patch","-s","-o","-",str(d/"MachineInactivity-old.h"),str(HERE/"MachineInactivity.patch")],stdout=out,check=True)
        assert git_blob((d/"MachineInactivity-candidate.h").read_bytes())=="db964fbbec523173b3195fdcbcb51ae7326e55fb"
        exe=d/"replay"
        subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(d),str(HERE/"domain-replay.cpp"),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
if __name__=="__main__":
    main()
