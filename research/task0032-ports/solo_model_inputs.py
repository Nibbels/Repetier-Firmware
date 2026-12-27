"""Exercise the historical inputs from two ordinary push simulations locally.

Use a trusted 1b16d032 checkout, Python 3.11+, Linux, g++ and Node.js.
Only the dependency paths and retained test outputs are compared.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import solo_consumer_scope as scope
from solo_host_edges import source_pins


def costs(files, historical, work):
    data = list(historical["archivedInputs"])
    modules = [scope.base.TOOLS+n for n in historical["requiredCjs"]]
    inputs = modules+data
    entry = scope.base.TOOLS+"linked-cost-sweep.cjs"
    controls = 0
    env = {k:v for k,v in os.environ.items() if k not in ("NODE_PATH", "NODE_OPTIONS")}
    for bad in [None]+[name for name in inputs if name != entry]:
        base = work/("reference" if bad is None else Path(bad).name)
        for name in inputs:
            if bad == name and name in modules:
                continue
            dst = base/name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(files[name] + (b"\n" if bad == name else b""))
        if bad is None:
            for check in ("demand-model.cjs","queue-model.cjs"):
                subprocess.run(["node",scope.base.TOOLS+check,"--self-test"],
                               cwd=base, check=True, stdout=subprocess.DEVNULL, env=env)
        test = subprocess.run(["node", entry], cwd=base, capture_output=True, env=env)
        if bad is None:
            test.check_returncode()
            result = json.loads(test.stdout)
            assert len(result["rows"]) == 1440 and len(result["summary"]) == 16
            assert all(row["n"] == 90 for row in result["summary"])
            assert {row["board"] for row in result["summary"]} == {
                "RF1000", "RF2000", "RF2000v2", "RF2000-X44"}
            print("sweep", len(result["rows"]), sha256(test.stdout).hexdigest(), flush=True)
        else:
            assert test.returncode != 0 and not test.stdout
            message = ("pinned evidence mismatch "+bad if bad in data else
                       "Cannot find module './"+Path(bad).name+"'")
            assert message.encode() in test.stderr, (bad, test.stderr[:160])
            controls += 1
    assert controls == 8
    print("rejected",controls,flush=True)


def phase(files, work):
    folder = scope.base.TOOLS
    replay = "compare-phase-clock-replay.cpp"
    header = "compare-phase-clock.h"
    reports = []
    for mode, name in (("current", "Repetier/ComparePhaseClock.h"), ("fixture", folder+header)):
        base = work/mode
        base.mkdir()
        (base/replay).write_bytes(files[folder+replay])
        (base/header).write_bytes(files[name])
        subprocess.run(["g++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-MMD", "-MF", "replay.d",
                        replay, "-o", "replay"], check=True, cwd=base)
        assert header in (base/"replay.d").read_text().split()
        reports.append(subprocess.check_output([base/"replay"], cwd=base))
    assert reports[0] == reports[1]
    assert reports[0].startswith(b"compare-phase clock: 3200000 operations, 76836 admitted edges, ")
    print("phase",reports[0].decode().strip(),flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Require the original 1b16d032 checkout with assertions enabled")
    files = source_pins(Path(sys.argv[1]).resolve())
    historical = scope.historical(files)
    print(subprocess.check_output(["node", "--version"], text=True).strip(),
          subprocess.check_output(["g++", "--version"], text=True).splitlines()[0], flush=True)
    with tempfile.TemporaryDirectory() as work:
        costs(files, historical, Path(work).resolve())
        phase(files, Path(work).resolve())
