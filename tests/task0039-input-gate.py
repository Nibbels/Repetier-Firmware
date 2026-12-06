#!/usr/bin/env python3
"""Exercise the actual native provenance gate against permitted and rejected inputs."""
import importlib.util
from pathlib import Path
import tempfile
import sys

# importlib may otherwise write a .pyc for the module before its own guard.
sys.dont_write_bytecode = True

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("native",ROOT/"tools/task0039-native-build.py")
native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
with tempfile.TemporaryDirectory() as d:
    base=Path(d)
    toolchain=base/"toolchain"
    bin_dir=toolchain/"bin";bin_dir.mkdir(parents=True)
    build=base/"build";build.mkdir()
    temp=build/"tmp";temp.mkdir()
    gcc=toolchain/"lib/gcc/avr/7.3.0/avr6";gcc.mkdir(parents=True)
    avr=toolchain/"avr/lib/avr6";avr.mkdir(parents=True)
    paths=[gcc/"libgcc.a",*(avr/n for n in ("libm.a","libc.a","libatmega2560.a","crtatmega2560.o"))]
    for p in paths:p.touch()
    obj=build/"real.o";obj.touch()
    known={obj.resolve()}
    for p in [*paths,obj,temp/"ccA12b.ltrans0.ltrans.o","linker stubs"]:
        assert native.permitted_load(str(p),bin_dir,build,known),p
    for p in [gcc/"foreign.a",avr/"core.a",avr/"unowned.o",temp/"foreign.o",temp/"ccA12b.ltrans0.o",
              temp/"nested/ccA12b.ltrans0.ltrans.o",base/"unknown.o",toolchain/"bin/unowned.o"]:
        assert not native.permitted_load(str(p),bin_dir,build,known),p
    # Resolve symlinks before deciding provenance.
    foreign=base/"unowned.a";foreign.touch()
    symlink=avr/"libm.a";symlink.unlink();symlink.symlink_to(foreign)
    assert not native.permitted_load(str(symlink),bin_dir,build,known)
    for p in [native.FIRMWARE/"HAL.h",toolchain/"avr/include/avr/io.h",
              toolchain/"lib/gcc/avr/7.3.0/include/stdint.h"]:
        assert native.permitted_dependency(p,bin_dir),p
    for p in [base/"unknown.h",avr/"some.h",temp/"core.h",toolchain/"libraries/test.h"]:
        assert not native.permitted_dependency(p,bin_dir),p
print("Native input gate positive/negative paths PASS")
