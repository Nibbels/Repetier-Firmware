"""Measure header use in six actual host replays and three standalone oracles.

For the pinned firmware checkout, run on Linux with g++ and Python 3.11+.
The build wrapper only requests one extra dependency file per invocation.
No conclusion about unexecuted tests, firmware images or removal of files.
"""
import json
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import solo_consumer_scope

WRAPPER = """#!/usr/bin/env python3
import json, os, subprocess, sys, tempfile
from hashlib import sha256
from pathlib import Path

with tempfile.NamedTemporaryFile(dir=os.environ["OBS"], suffix=".d", delete=False) as fp:
    dep = Path(fp.name)
subprocess.run([os.environ["REAL_CXX"], *sys.argv[1:], "-MMD", "-MF", dep], check=True)
values = dep.read_text().replace(chr(92)+chr(10), " ").split()[1:]
paths = {str(Path(x).resolve()): sha256(Path(x).read_bytes()).hexdigest() for x in values}
dep.with_suffix(".json").write_text(json.dumps(paths))
"""

# Number of compiler calls and actual include paths required in each.
# The pause replay also builds an alternate settings tree. Its files are
# checked separately from direct references into the production tree.
HOST = {
    "energy-period-exact": (1, ["Repetier/PreparedDirectProfile.h", "Repetier/ExactQueuedPeriod.h"]),
    "m400-compensation": (1, ["Repetier/ZMotion.h", "Repetier/BedMeshProfileGrid.h"]),
    "physical-e-clock": (1, ["Repetier/PhysicalEClock.h"]),
    "task0032-queue-junction": (4, ["tools/task0032/junction-reference.h"]),
    "task0044-grid": (1, ["tests/task0032-ramp.inc"]),
    "pause-sense-offset": (3, ["Repetier/PreparedStepCadence.h", "Repetier/RampArithmetic.h"]),
}
STANDALONE = {
    "motion-domain-replay": ("tools/task0032/junction-reference.h", "undefined,float-cast-overflow"),
    "physical-schedule-replay": ("Repetier/PreparedStepCadence.h", "undefined"),
    "ramp-arithmetic-replay": ("Repetier/RampArithmetic.h", "undefined,float-cast-overflow"),
}


def run(root, work):
    real = shutil.which("c++")
    assert real and not any(c.isspace() for c in str(root)+str(work))
    print(subprocess.check_output([real, "--version"], text=True).splitlines()[0], flush=True)
    wrapper = work / "c++"
    wrapper.write_text(WRAPPER)
    wrapper.chmod(0o700)
    env = dict(os.environ, PATH=str(work)+os.pathsep+os.environ["PATH"], CXX=str(wrapper),
               TMPDIR=str(work), REAL_CXX=real)
    result = {}
    for name in (*HOST, *STANDALONE):
        folder = work / name
        folder.mkdir()
        env["OBS"] = str(folder)
        if name in HOST:
            count, headers = HOST[name]
            cmd = [sys.executable, "-B", str(root / "tests" / (name+".py"))]
        else:
            header, checks = STANDALONE[name]
            count, headers = 1, [header]
            cmd = [str(folder / "run")]
            subprocess.run([wrapper, "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize="+checks, "-fno-sanitize-recover=all",
                            root / "tools/task0032" / (name+".cpp"), "-o", *cmd],
                           cwd=root, env=env, check=True)
        subprocess.run(cmd, check=True, env=env, cwd=root, stdout=subprocess.DEVNULL)
        paths = [json.loads(f.read_text()) for f in folder.glob("*.json")]
        assert len(paths) == count
        matched = {}
        for header in headers:
            h = root / header
            direct = variant = 0
            for row in paths:
                (actual,) = [p for p in row if Path(p).name == h.name]
                assert row[actual] == sha256(h.read_bytes()).hexdigest()
                if Path(actual) == h:
                    direct += 1
                else:
                    assert name == "pause-sense-offset"
                    assert Path(actual).parent.name == "digit-zero-variant"
                    assert Path(actual).is_relative_to(work)
                    variant += 1
            assert variant == int(name == "pause-sense-offset")
            matched[header] = dict(direct=direct, verifiedCopies=variant)
        result[name] = dict(compilerCalls=count, matches=matched)
    return result


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply the pinned 1b16d032 checkout with assertions enabled")
    root = Path(sys.argv[1]).resolve()
    data, _ = solo_consumer_scope.sources(root)
    assert all("tests/"+name+".py" in data for name in HOST)
    assert all("tools/task0032/"+name+".cpp" in data for name in STANDALONE)
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(run(root, Path(work).resolve()), indent=2))
