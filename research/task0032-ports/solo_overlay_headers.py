#!/usr/bin/env python3
"""Measure inherited host fixtures on the pinned #2995 sources.

Python 3.11+, Linux, GCC. Run against the original, trusted source tree.
Only compiler dependencies and generated input fragments are inspected.
Reading an input does not imply execution of every scenario in that file.
"""
from collections import Counter
import runpy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def translated(path, table):
    source = path.read_text().replace("#pragma once", "").replace("#include <avr/pgmspace.h>", "")
    source = source.replace("[] PROGMEM", "[]")
    for idx in ("i+1", "i"):
        source = source.replace(f"pgm_read_word({table}+{idx})", f"{table}[{idx}]")
    return source


def observe():
    base = Path(os.environ["CHECKOUT"])
    with tempfile.NamedTemporaryFile(dir=os.environ["OBS"], suffix=".d", delete=False) as fp:
        dep = Path(fp.name)
    subprocess.run([os.environ["REAL_CXX"], *sys.argv[1:], "-MMD", "-MF", dep], check=True)
    words = dep.read_text().replace(chr(92)+chr(10), " ").split()[1:]
    paths = [Path(p).resolve() for p in words]
    source, = [p for p in paths if p.suffix == ".cpp"]
    record = {"source": source.name}
    if source.name == "task0044-grid.cpp":
        assert base/"tests/task0032-ramp.inc" in paths
        grid, = [p for p in paths if p.name == "queue.inc"]
        record["slots"] = int(re.search(r'uint8_t capacity = (\d+);', grid.read_text())[1])
        record["includesRamp"] = True
    elif source.name == "pause-sense-offset.cpp":
        fixture, = [p for p in paths if p.name == "pause-sense-offset-firmware.inc"]
        body = fixture.read_text()
        record["slots"] = int(re.search(r'fixtureQueueCapacity = (\d+);', source.read_text())[1])
        roots = [translated(base/f, name) for f, name in [
            ("Repetier/FastRoot98.h", "roots1024Upper"),
            ("research/task0039/FastRoot98.h", "roots1024")]]
        assert roots[0] != roots[1]
        assert all(body.count(fragment) == 1 for fragment in roots)
        record["includesTwoRoots"] = True
    else:
        raise AssertionError(("unexpected C++ input", source.name))
    dep.with_suffix(".json").write_text(json.dumps(record))


def static_variants(tests):
    # Evaluate the existing generators, without running their scenarios.
    cpp, py, *_ = runpy.run_path(str(tests/"task0043-first-model.py"))["inputs"](tests)
    assert cpp.count('#include "pause-sense-offset-firmware.inc"') == 1
    assert py.count('reference_root = host_root(tests.parent / "research/task0039/FastRoot98.h"') == 1
    assert py.count("fragments = [root, reference_root,") == 1
    stage = runpy.run_path(str(tests/"task0043-motion-context.py"))["staged_runner"]
    motion = stage((tests/"start-line-motion.py").read_text())
    assert motion.count('(tests / "pause-sense-offset.py").read_text') == 1
    assert motion.count('subprocess.run([sys.executable, overlay / "run.py"]') == 1


GRID = "task0044-grid.cpp"
PAUSE = "pause-sense-offset.cpp"
DEPTH = [24, 32, 40, 48]
EXPECTED = {
    "start-line-motion": [(PAUSE, 40)],
    "task0043-prime-outcome": [(PAUSE, 40)],
    "task0032-drv8711-pause": [(PAUSE, 40)] * 2,
    "task0044-depth": [(cpp, n) for cpp in (GRID, PAUSE) for n in DEPTH],
}


def run(root, work, z):
    real = shutil.which("c++")
    assert real and not any(c.isspace() for c in str(root)+str(work))
    print(subprocess.check_output([real, "--version"], text=True).splitlines()[0], flush=True)
    compiler = work/"c++"
    compiler.write_bytes(Path(__file__).read_bytes())
    compiler.chmod(0o700)
    env = dict(os.environ, CXX=str(compiler), REAL_CXX=real, CHECKOUT=str(root), TMPDIR=str(work),
               PATH=str(work)+os.pathsep+os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1")
    for name in EXPECTED:
        folder = work/name
        folder.mkdir()
        env["OBS"] = str(folder)
        proc = subprocess.run([sys.executable, "-B", root/"tests"/(name+".py")],
                              check=True, env=env, cwd=root, stdout=subprocess.PIPE)
        rows = [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))]
        inputs = Counter((r["source"], r["slots"]) for r in rows)
        assert inputs == Counter(EXPECTED[name]), (name, inputs)
        assert all(r["includesTwoRoots" if r["source"] == PAUSE else "includesRamp"] for r in rows)
        assert proc.stdout == z.read("host/"+name+".txt"), name
        print(name, len(rows), sorted(inputs.items()), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    if Path(sys.argv[0]).name == "c++":
        observe()
    else:
        from zipfile import ZipFile
        from solo_host_edges import source_pins
        import solo_consumers as base
        if len(sys.argv) != 3:
            raise SystemExit("Require the original 1b16d032 checkout and #2995 ZIP")
        root, archive = [Path(arg).resolve() for arg in sys.argv[1:]]
        source_pins(root)
        base.archive(archive, base.CI)
        static_variants(root/"tests")
        with ZipFile(archive) as z, tempfile.TemporaryDirectory() as work:
            run(root, Path(work).resolve(), z)
