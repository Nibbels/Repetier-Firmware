#!/usr/bin/env python3
"""Archived CU-053 heat-timeout proposal replay, not an integrated or hardware proof."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BASE="f2edf50b097549c4cf5dc5afb14669c7a85ef244"
RFBASE="9cef2bdca56adf5e74d3954fa1d76998c9c7aa94"

def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def source(ref,path):
    return subprocess.check_output(["git","-C",str(ROOT),"show",ref+":"+path])

def main():
    old=source(BASE,"Repetier/MachineInactivity.h")
    assert blob(old)=="033e4a57ab8bd4b1b2c8b4cb6fa31348bffcfeda"
    rf=source(RFBASE,"Repetier/RF.cpp")
    assert blob(rf)=="26baae3ddcb43990c27e0415461de56cb35b8dc1"
    standby=rf[rf.index(b"void handleStartStandby("):rf.index(b"\nvoid outputObject(")]
    assert hashlib.sha256(standby).hexdigest()=="290223df27164a7376cdfc9c1a0c6ad1c8d460bcd5dc27ee3d4c16a59913a9b8"
    assert blob((HERE/"standby-heat.inc").read_bytes())=="066f1aea58b1253a80c1c38c802d770b33b439b7"
    with TemporaryDirectory(prefix="cu053-heat-") as tmp:
        d=Path(tmp)
        (d/"MachineInactivity-old.h").write_bytes(old)
        with (d/"MachineInactivity-heat.h").open("wb") as out:
            subprocess.run(["patch","-s","-o","-",str(d/"MachineInactivity-old.h"),str(HERE/"MachineInactivity.patch")],stdout=out,check=True)
        assert blob((d/"MachineInactivity-heat.h").read_bytes())=="0eaa0e2bec120fbcc28e1ef9ed5bf18a6d32d793"
        cxx=[os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(d)]
        exe=d/"replay"
        subprocess.run(cxx+[str(HERE/"domain-replay.cpp"),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
        for tools in (1,2):
            subprocess.run(cxx+[f"-DNUM_EXTRUDER={tools}",str(HERE/"actor-replay.cpp"),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
if __name__=="__main__":
    main()
