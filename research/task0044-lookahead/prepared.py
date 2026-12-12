"""Compile an additional storage probe in the existing motion host fixture."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[1] / "tests"


def once(text, key, value):
    if text.count(key) != 1:
        raise ValueError(f"Unexpected host fixture marker {key!r}")
    return text.replace(key, value)


# Reuse the maintained firmware extraction and its headers. Run only the
# extra scenario, with the C++ test and its build script staged in tmp.
source = (TESTS / "pause-sense-offset.cpp").read_text()
marker = '    if (!std::strcmp(argv[1], "direct-stop-positive")'
source = once(source, marker, '''    if (!std::strcmp(argv[1], "storage44")) {
        #include "prepared.inc"
        return 0;
    }
''' + marker)
script = (TESTS / "pause-sense-offset.py").read_text()
stop = '        subprocess.run([*compile_replay, "-o", str(executable)], check=True)'
if script.count(stop) != 1:
    raise ValueError("Check fixture build entry point")
script = script.split(stop)[0]
script = once(script, "tests = Path(__file__).resolve().parent", f"tests = Path({str(TESTS)!r})")
script += '''        compile_replay[-1:] = [
            "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
            "-I", str(tests), "-I", str(tests.parent / "research/task0044-lookahead"),
            str(Path(__file__).with_suffix(".cpp"))]
        subprocess.run([*compile_replay, "-o", str(executable)], check=True)
        subprocess.run([str(executable), "storage44"], check=True)

main()
'''
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "probe.py"
    path.write_text(script)
    path.with_suffix(".cpp").write_text('#include "cells.h"\n#include <cstdio>\n' + source)
    run = subprocess.run([sys.executable, "-B", path], check=True, cwd=TESTS,
                         stdout=subprocess.PIPE, text=True,
                         env={**os.environ, "PYTHONPATH": str(TESTS)})

sys.dont_write_bytecode = True
from scales import prepared_path

windows = {"circle": [], "circle+E": []}
for line in run.stdout.splitlines():
    if line.startswith("grid44 "):
        _, label, *row = line.split()
        windows[label].append(tuple(map(int, row)))
    else:
        print(line)
witness = []
for label, window in windows.items():
    prepared_path(label, window, witness)
if len(sys.argv)>1:
    assert witness
    print("Maximum aligned ratio bits", max(max(n,d).bit_length() for n,d,_,_ in witness))
    subprocess.run([sys.argv[1],"--grid"],check=True,text=True,
                   input="".join(f"{n} {d} {e} {r}\n" for n,d,e,r in witness))
