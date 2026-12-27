"""Static supplement to solo_consumers.py for pinned event 92c853c8.

Same three inputs. Scan the 253 Python entry points and three workflows.
No execution of repository code. Classify direct Task0032/39 shell command
paths by job eligibility, not job outcome. Include explicit alternate source
trees by relative name and expand two reviewed kinds of literal shell loops.
Exclude comments, hashes, dynamic imports, general transitive closure and
non-Python test discovery. No deletion, release or timing finding.
"""

import ast
import json
import re
import sys
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path
from zipfile import ZipFile

import solo_consumers as base

PIN = "c224e78dd5b69aa81d933ca1d98d4e360c2efd42679402068635a000ddeb3478"
SIM = "task0032-simulation"
HISTORY = "github.event_name == 'workflow_dispatch' && github.ref_name == 'task/Task0032-resend-preflight' && inputs.historical"
COSTS = (
    "research/task0032-step-output/linked-baseline-summary.json",
    "research/task0032-planner-queue/REPORT.md",
    "tools/task0033/transport-contract-results.json",
)


def blob(b):
    return sha1(f"blob {len(b)}\0".encode() + b).hexdigest()


def sources(root):
    data = base.selected(root)
    prior = {p for p in data if p.startswith("tests/") and p.endswith(".py")}
    extra = [
        *COSTS,
        "tools/task0039-overflow-readiness.py",
        "tools/task0039-linked-inventory.py",
        "tools/task0039-native-build.py",
    ]
    for glob, n in [("tests/*.py", 253), (".github/workflows/*.yml", 3)]:
        names = sorted(p.relative_to(root).as_posix() for p in root.glob(glob))
        assert len(names) == n
        extra.extend(names)
    more = {p: (root / p).read_bytes() for p in sorted(extra)}
    digest = "".join(k + " " + sha256(v).hexdigest() + "\n" for k, v in more.items())
    assert len(more) == 262 and sha256(digest.encode()).hexdigest() == PIN
    assert data.keys() & more.keys() == prior and len(prior) == 41
    return data | more, prior


def workflows(data):
    # Frozen YAML layout, not a general shell parser. The entire files are pinned.
    result = {}
    classes = Counter()
    for path, b in data.items():
        if not path.startswith(".github/workflows/"):
            continue
        workflow = Path(path).stem
        jobs = b.decode().split("\njobs:\n")[1]
        for name, body in re.findall(
            r"^  ([\w-]+):\n(.*?)(?=^  [\w-]+:|\Z)", jobs, re.MULTILINE | re.DOTALL
        ):
            condition = re.findall("^    if: (.+)", body, re.MULTILINE)
            gate = condition[0] if condition else ""
            kind = (
                "push"
                if not gate or "github.event_name == 'push'" in gate
                else "historical"
                if gate == HISTORY
                else "conditional"
            )
            if workflow == SIM:
                classes[kind] += 1
            targets = set()
            loops = {}
            for line in body.splitlines():
                line = line.strip().removeprefix("- run: ").removeprefix("run: ")
                loop = re.match(r"for (name|test) in ([\w .-]+); do", line)
                if loop:
                    loops[loop[1]] = loop[2].split()
                if not line.startswith(
                    ("python3 ", "g++ ", "c++ ", "node ", '"$RUNNER_TEMP/planner-venv/bin/python" ')
                ):
                    continue
                for target in re.findall(
                    r"(?:tools|tests)/task003[29][-/][\w$.-]+\.(?:cpp|py|cjs)\b", line
                ):
                    var = re.search(r"\$(\w+)", target)
                    if var:
                        targets.update(target.replace(var[0], x) for x in loops[var[1]])
                    else:
                        targets.add(target)
            assert targets <= data.keys(), targets - data.keys()
            result[workflow + "/" + name] = {"gate": kind, "paths": sorted(targets)}
    assert len(result) == 50 and classes == {"push": 2, "historical": 37, "conditional": 9}

    def group(push):
        return set().union(
            *(row["paths"] for row in result.values() if (row["gate"] == "push") == push)
        )

    a, b = group(True), group(False)
    assert (len(a), len(b), len(a & b), len(b - a)) == (36, 86, 9, 77)
    assert [p for p in b if p.startswith("tests/")] == ["tests/task0032-drv8711-pause.py"]
    assert len(result["firmware-check/verify"]["paths"]) == 28
    assert len(result["task0039-native/native"]["paths"]) == 4
    return {
        "simulationJobs": classes,
        "pushPaths": len(a),
        "conditionalPaths": len(b),
        "sharedPaths": sorted(a & b),
        "onlyConditional": len(b - a),
        "jobs": result,
    }


def historical(data):
    def source(name):
        return data[base.TOOLS + name].decode()

    sweep = source("linked-cost-sweep.cjs")
    contract = source("transport-handoff.cjs")
    pins = {}
    for path in COSTS:
        ref = contract if path.startswith("tools/") else sweep
        assert 'path:"' + path + '"' in ref and 'blob:"' + blob(data[path]) + '"' in ref
        pins[path] = blob(data[path])
    for key in ("transport", "provenance.planner", "provenance.step"):
        assert f"pinned({key}.path,{key}.blob)" in sweep
    needed = {"linked-cost-sweep.cjs"}
    while True:
        more = {
            ref
            for name in needed
            for ref in re.findall(r'require\("\./([\w-]+\.cjs)"\)', source(name))
        }
        if more <= needed:
            break
        needed |= more
    assert len(needed) == 6
    replay = source("compare-phase-clock-replay.cpp")
    assert replay.startswith('#include "compare-phase-clock.h"') and "edgeDeadline(" not in replay
    old = source("compare-phase-clock.h")
    current = data["Repetier/ComparePhaseClock.h"].decode()
    addition = current[
        current.index("    // Earliest phase for a physical edge") : current.index(
            "    // Earliest compare-relative phase"
        )
    ]
    assert "int32_t edgeDeadline(uint16_t minimumTicks)" in addition
    assert current.replace(addition, "") == old and "edgeDeadline(" not in old
    assert b"physicalClock_.edgeDeadline(period)" in data["Repetier/ZMotion.cpp"]
    return {
        "archivedInputs": pins,
        "requiredCjs": sorted(needed),
        "phaseReplayOmits": "edgeDeadline",
    }


def host(data, prior, ci):
    commands = ci.read("host/commands.txt").decode().splitlines()
    python = {
        cmd.removeprefix("/usr/bin/python3 " + base.REPO) for cmd in commands if cmd.endswith(".py")
    }
    assert len(python) == 253 and python == {
        k for k in data if k.startswith("tests/") and k.endswith(".py")
    }
    tools = {Path(k).name for k in data if k.startswith((base.TOOLS, "tools/task0039-"))}
    modules = {name[:-3] for name in tools if name.endswith(".py")}
    mentions = {}
    for name in sorted(python):
        assert "host/" + Path(name).stem + ".txt" in ci.namelist()
        tree = ast.parse(data[name])
        hits = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                hits.update(set(re.findall(r"[\w.-]+\.(?:cpp|py|h|inc|cjs)\b", node.value)) & tools)
            if isinstance(node, ast.Import):
                hits.update(alias.name for alias in node.names if alias.name in modules)
            if isinstance(node, ast.ImportFrom) and node.module in modules:
                hits.add(node.module)
        if hits and name not in prior:
            mentions[name] = sorted(hits)
    assert set(mentions) == {
        "tests/" + s + ".py"
        for s in (
            "communication-format",
            "energy-period-exact",
            "physical-e-clock",
            "task0039-input-gate",
        )
    }
    # Retired names trigger exact blob and hit-count checks only when found.
    code = data["tests/communication-format.py"]
    assert b"if not matches:\n            continue" in code
    assignments = {
        n.targets[0].id: n.value
        for n in ast.walk(ast.parse(code))
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
    }
    retired = ast.literal_eval(assignments["retired"])
    pins = ast.literal_eval(assignments["historical"])
    assert sorted(n for _, n in pins.values()) == [1, 2, 2]
    regex = re.compile(r"\b(?:" + "|".join(map(re.escape, retired)) + r")\b")
    for path, (digest, count) in pins.items():
        assert blob(data[path]) == digest
        assert sum(bool(regex.search(l)) for l in data[path].decode().splitlines()) == count
        assert f"{path} {digest} {count}" in ci.read("host/communication-format.txt").decode()
    assert b'str(root/"Repetier")' in data["tests/energy-period-exact.py"]
    assert (
        b'#include "../../Repetier/PhysicalEClock.h"'
        in data[base.TOOLS + "physical-e-clock-replay.cpp"]
    )
    assert b"PhysicalEClock::prepareInterval(" in data["Repetier/Extruder.cpp"]
    assert b"PhysicalEClock::takeOffset(" in data["Repetier/HAL.cpp"]
    for key, line in [
        ("energy-period-exact", "65536 exact shared"),
        ("physical-e-clock", "638662 exact-real"),
        ("task0039-input-gate", "positive/negative paths PASS"),
        ("task0034-guarded-drive", base.BOARD + " guarded drive replay passed"),
    ]:
        assert line.encode() in ci.read("host/" + key + ".txt")
    assert (
        b'for script in ("task0044-grid", "pause-sense-offset")' in data["tests/task0044-depth.py"]
    )
    depth = ci.read("host/task0044-depth.txt").decode()
    for n in (24, 32, 40, 48):
        assert f"{n} slots, {(n - 3) * 88 * 3} brake cuts passed" in depth
    return {
        "pythonEntries": len(python),
        "prior": len(prior),
        "additional": len(python - prior),
        "literalOrImportMatchesInAdditional": mentions,
        "conditionalBlobChecks": pins,
    }


def main(root, a, b):
    data, prior = sources(root)
    base.archive(a, base.CI)
    base.archive(b, base.NATIVE)
    with ZipFile(a) as ci, ZipFile(b) as native:
        base.headers(ci, native, data)
        base.evidence(ci, data)
        summary = {
            "commit": base.SHA,
            "uniqueInputs": len(data),
            "host": host(data, prior, ci),
            "history": historical(data),
            "workflow": workflows(data),
            "scope": "Pinned static paths and archived records. No optional run or deletion inferred.",
        }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(
            "Require assertions and source checkout, Arduino #2994 ZIP, native #1430 ZIP"
        )
    main(*map(Path, sys.argv[1:]))
