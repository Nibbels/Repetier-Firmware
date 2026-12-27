"""Read-only Task0032 consumer checks for RF2000-X44, 1b16d032.

Arguments: matching source root, Arduino #2995 ZIP, native #1431 ZIP.
The source pin covers the 473 files selected below. The test census follows
the 35 direct Task0032 Python commands and their ordinary project imports.
Selected generated inputs and historical oracles are checked separately.
No importing of project code, compilation, test execution or network access.
No claims about other tests, workflows, all dynamic consumers, final linked
code retention, removable files or readiness for release.
"""

import ast
import json
import sys
from collections import Counter
from hashlib import file_digest, sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

SHA = "1b16d0320fe91624862b47eaf07987b5c74c0f00"
BOARD = "RF2000-X44"
SKETCH = BOARD + "/build/sketch/"
CI = "c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61"
NATIVE = "811db3bf902b9e6ddee4b51e8bfe77f30b800e5fb6398bee209967a8ed2effde"
ELF = "f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b"
INPUT = "9c46699b390d00e22bfca3cc9261b4fe535b9814915c214d2a9509a9751c296f"
TOOLS = "tools/task0032/"
REPO = "/home/runner/work/Repetier-Firmware/Repetier-Firmware/"


def archive(path, digest):
    with path.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == digest
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        status = json.loads(z.read("summary.json"))
        assert status["sha"] == SHA and not status["failures"]
        assert (
            sha256(z.read(BOARD + "/build/Repetier.ino.elf")).hexdigest()
            == status["targets"][BOARD]["elf_sha256"]
        )


def selected(root):
    paths = [
        "tools/task0003-baseline.py",
        "tools/task0039-ascii-candidates.py",
        "tools/task0039-math-candidates.py",
        "tools/task0039-compare-builds.py",
        "tools/avr-motion-diagnostics/linked_motion.py",
        "tests/task0027-timer-wait.py",
        "tests/bed-mesh.cpp",
        "tests/m400-compensation.py",
        "tests/bed-mesh.py",
        "tests/pause-jog-handoff.inc",
        "tests/pause-sense-offset.cpp",
        "tests/pause-sense-offset.py",
        "tests/scan_settings_variant.py",
        "tests/task0044-stream.inc",
        "tests/task0044-grid-publication.py",
        "tests/task0044-grid.cpp",
        "tests/task0044-grid.py",
        "research/task0039/FastRoot98.h",
        "research/task0032-step-output/linked_timer1.py",
    ]
    for folder, pattern, suffixes, count in (
        ("Repetier", "*", (".h", ".cpp", ".ino", ".txt", ".bat", ""), 204),
        (TOOLS, "*", (".h", ".cpp", ".cjs", ".py", ".inc"), 213),
        ("tests", "task0032-*", (".py", ".cpp", ".inc"), 37),
    ):
        names = [
            p.relative_to(root).as_posix()
            for p in (root / folder).glob(pattern)
            if p.is_file() and p.suffix in suffixes
        ]
        assert len(names) == count
        paths.extend(names)
    data = {name: (root / name).read_bytes() for name in sorted(paths)}
    record = "".join(k + " " + sha256(v).hexdigest() + "\n" for k, v in data.items())
    assert len(data) == 473 and sha256(record.encode()).hexdigest() == INPUT
    return data


def bundle(ci, data):
    # mesh_live_diagnostic.bundle archives ALL Task0032 Python scripts, even
    # candidate generators. Bundle membership alone never shows execution.
    assert b"(ROOT/'tools/task0032').glob('*.py')" in data[TOOLS + "mesh_live_diagnostic.py"]
    with ZipFile(BytesIO(ci.read("task0032/mesh-live-source.zip"))) as z:
        m = json.loads(z.read("mesh-live-source-manifest.json"))
        scripts = {k for k in data if k.startswith(TOOLS) and k.endswith(".py")}
        extra = {
            "tools/avr-motion-diagnostics/linked_motion.py",
            "Repetier/Ui.h",
            "research/task0032-step-output/linked_timer1.py",
        }
        assert m["testedMerge"] == SHA and len(scripts) == 171
        assert set(m["files"]) == scripts | extra
        for path, digest in m["files"].items():
            b = z.read(path)
            assert sha256(b).hexdigest() == digest
            assert data[path] == b
    return {"allTask0032Python": len(scripts), "totalSources": len(m["files"])}


def sketch(ci, data):
    inventory = json.loads(ci.read("host/task0039-arduino-inventory.txt"))
    assert inventory["source_sha"] == SHA and len(inventory["sources"]) == 200
    # Arduino added exactly one path marker per source and an empty entry unit.
    for name, b in data.items():
        if not name.startswith("Repetier/") or not name.endswith((".cpp", ".h", ".ino")):
            continue
        assert inventory["sources"][name]["sha256"] == sha256(b).hexdigest()
        generated = name.endswith(".ino")
        prefix = b"#include <Arduino.h>\n" if generated else b""
        prefix += f'#line 1 "{REPO}{name}"\n'.encode()
        assert ci.read(SKETCH + Path(name).name + (".cpp" if generated else "")) == prefix + b + (
            b"\n" if generated else b""
        )


def sketch_deps(z, native):
    # Match directory AND basename. Two test headers have production names.
    root = REPO + "Repetier/" if native else "/tmp/rfx000-p0-zh0ouwlb/" + SKETCH
    other = "/home/runner/work/_temp/avr-toolchain/" if native else "/home/runner/.arduino15/"
    rows = {}
    for path in z.namelist():
        if not path.startswith(SKETCH) or not path.endswith(".cpp.d"):
            continue
        tokens = z.read(path).decode().replace(chr(92) + "\n", " ").split()[1:]
        src = Path(path).name[:-2]
        assert tokens[0] == root + src
        assert all(t.startswith((root, other)) and ".." not in t.split("/") for t in tokens)
        names = {t[len(root) :] for t in tokens if t.startswith(root)}
        assert all("/" not in n for n in names)
        rows[src] = names
    if not native:
        assert rows.pop("Repetier.ino.cpp") == {"Repetier.ino.cpp"}
    assert len(rows) == 51
    return rows


def headers(ci, native, data):
    sketch(ci, data)
    common = sketch_deps(ci, False)
    assert common == sketch_deps(native, True)
    counts = Counter(name for includes in common.values() for name in includes)
    assert len(counts) == 196 and sum(counts.values()) == 3669
    assert all("Repetier/" + n in data for n in counts)
    pairs = {
        "cmp-cadence.h": "CmpCadence.h",
        "compare-deadline.h": "CompareDeadline.h",
        "StopTailEnergy.h": "StopTailEnergy.h",
        "compare-phase-clock.h": "ComparePhaseClock.h",
        "PreparedDirectProfile.h": "PreparedDirectProfile.h",
        "resend-policy.h": "ResendPolicy.h",
    }
    identical = []
    for old, current in pairs.items():
        assert counts[current] > 0
        if data[TOOLS + old] == data["Repetier/" + current]:
            identical.append(old)
    assert identical == ["cmp-cadence.h", "compare-deadline.h", "StopTailEnergy.h"]
    for name in ("PreparedStepCadence.h", "RampArithmetic.h"):
        assert "Repetier/" + name in data and not counts[name]
    return {
        "arduinoSketchUnits": 52,
        "nativeSketchUnits": 51,
        "sharedLocalFiles": len(counts),
        "sharedLocalIncludesAndSources": sum(counts.values()),
        "unitsPerSelectedHeader": {
            k: counts[k]
            for k in sorted(
                [*pairs.values(), "FastRoot98.h", "PreparedStepCadence.h", "RampArithmetic.h"]
            )
        },
        "sameBytes": identical,
        "differentBytes": sorted(set(pairs) - set(identical)),
    }


def host(ci, data):
    assert b'(ROOT / "tests").glob("*.py")' in data["tools/task0003-baseline.py"]
    commands = ci.read("host/commands.txt").decode().splitlines()
    python = [
        cmd.removeprefix("/usr/bin/python3 " + REPO) for cmd in commands if cmd.endswith(".py")
    ]
    assert len(python) == len(set(python)) == 254
    selected_tests = {n for n in data if n.startswith("tests/") and n.endswith(".py")}
    assert selected_tests <= set(python) and "tests/task0039-arduino-inventory.py" in python
    names = [p for p in python if p.startswith("tests/task0032-")]
    assert len(names) == 35 and set(names) == {
        n for n in data if n.startswith("tests/task0032-") and n.endswith(".py")
    }
    # Count static syntax only, including imports inside functions. A path
    # literal, a comment and an executed import are different evidence.
    imports = {}
    for path in names:
        assert ci.read("host/" + Path(path).stem + ".txt").strip()
        modules = set()
        for node in ast.walk(ast.parse(data[path])):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.add(node.module.split(".")[0])
        imports[path] = sorted(modules - set(sys.stdlib_module_names))
    modules = set().union(*imports.values())
    assert len(modules) == 31
    for module in modules:
        folder = "tools/avr-motion-diagnostics/" if module == "linked_motion" else TOOLS
        assert folder + module + ".py" in data
    assert b"tests/task0032-long-wait.py" in data["tests/task0027-timer-wait.py"]
    assert ci.read("host/task0027-timer-wait.txt").endswith(ci.read("host/task0032-long-wait.txt"))
    return {
        "directPython": len(python),
        "task0032": len(names),
        "selectedTestSources": len(selected_tests),
        "projectModules": len(modules),
        "projectImportSyntax": imports,
    }


def evidence(ci, data):
    def contains(path, *tokens):
        for token in tokens:
            assert token.encode() in data[path], (path, token)

    def log(path, *tokens):
        for token in tokens:
            assert token.encode() in ci.read(path), (path, token)

    def report(key):
        d = json.loads(ci.read("task0032/" + key + ".json"))
        row = d["boards"][BOARD]
        assert d["testedMerge"] == SHA and row["elfSha256"] == ELF
        return d, row

    contains("tests/m400-compensation.py", 'section("GCodeMotion.cpp", "void finishMotion()"',
             'section("BedMesh.cpp", "void recalculateZCompensation("')
    contains("Repetier/GCodeCommands.cpp", "case 400: return finishMotion();")
    contains("Repetier/GCodeMotion.cpp", "recalculateZCompensation();", "if (!Printer::needsCMPwait())")
    log("host/m400-compensation.txt",
        "M400 endpoint, reverse, limits, disabled CMP, pause, home and both stops PASS")
    # Older header locations alone cannot classify diagnostic dependencies.
    contains("tests/task0044-grid.py", 'tests / "task0044-grid.cpp"')
    contains("tests/task0044-grid.cpp", '#include "task0032-ramp.inc"', "rampDifferential();")
    contains("tests/task0032-ramp.inc", "paths==24 && slots==26186 && joins==63 && resumes==9")
    log("host/task0044-grid.txt", "PASS 24 ramp paths, 26186 slots, 63 joins, 9 re-arms")
    contains(
        "tests/task0044-grid-publication.py",
        "from grid_publication import",
        "import printline_layout",
    )
    contains(
        "tests/task0032-drv8711-pause.py",
        "tests/pause-sense-offset.cpp",
        "tests/pause-sense-offset.py",
    )
    contains(
        "tests/pause-sense-offset.py",
        "from scan_settings_variant import",
        "research/task0039/FastRoot98.h",
        'host_root(firmware / "FastRoot98.h", "roots1024Upper")',
        "fragments = [root, reference_root,",
    )
    contains(
        "tests/pause-sense-offset.cpp",
        '#include "PreparedStepCadence.h"',
        '#include "RampArithmetic.h"',
        '#include "task0044-stream.inc"',
        '#include "pause-jog-handoff.inc"',
        "shared98(input,true)",
    )
    assert data["research/task0039/FastRoot98.h"] != data["Repetier/FastRoot98.h"]
    log(
        "host/pause-sense-offset.txt",
        "16777216 parity/mantissa bit equivalences and exceptional values PASS",
    )
    contains(
        "tests/task0032-linked-proof-shapes.py",
        "tools/task0039-compare-builds.py",
        "tools/task0032/dms_foreground.py",
    )
    contains("tests/task0032-mesh-calibration.py", "tests/bed-mesh.py", "tests/bed-mesh.cpp")
    contains("tests/task0032-foreground.py", "research/task0032-step-output/linked_timer1.py")
    contains("tests/task0032-tool-motion.py", "task0032-tool-motion.cpp")
    log("host/task0032-tool-motion.txt", "RF2000-X44 PASS 146 finite controls")
    # Negative FIFO witness and old observer identity are live test inputs.
    contains("tests/task0032-uart-fifo2.py", "=frozen_witness()", "==-75")
    contains(TOOLS + "g1_hot_dor.py", "9e0b570b162bc9e95dd27f9a12d499570768295a", "slackCycles=-75")
    log(
        "host/task0032-uart-fifo2.txt",
        "22327 distinct-time",
        "12634 tied",
        "6 contract guards PASS",
    )
    contains(
        "tests/task0032-g1-pacing-scope.py",
        "SINGLE_GUARD_QUEUE_OBSERVER",
        "LEGACY_SINGLE_READ_SCHEMA",
    )
    log(
        "host/task0032-g1-pacing-scope.txt",
        "current_observer_cannot_claim_old_identity",
        "current_source_cannot_pass_historical_pin",
        "current_marker_cannot_be_omitted",
    )
    contains(
        "tests/task0032-source-spans.py",
        "joint-chain-window.py",
        "slow-e-overflow.py",
        "advance_service",
    )
    report("joint-chain-window")
    report("slow-e-overflow")
    # Independent reference, unselected schedule and ramp helpers.
    for name in ("tests/task0032-queue-junction.py", TOOLS + "motion-domain-replay.cpp"):
        contains(
            name, '#include "junction-reference.h"', "Task0032Reference::referenceProfileSpeed("
        )
    assert "Repetier/junction-reference.h" not in data
    contains("tests/task0032-queue-junction.py", 'str(ROOT/"tools/task0032")')
    log(
        "host/task0032-queue-junction.txt",
        "320 two-guard retirement interleavings PASS",
        "3 source-level",
    )
    log(
        "task0032/motion-domain-replay.log",
        "200000 exact quantized profile",
        "345318 exact rest caps",
    )
    contains(TOOLS + "physical-schedule-replay.cpp", '#include "physical-schedule.h"')
    contains(TOOLS + "physical-schedule.h", '#include "../../Repetier/PreparedStepCadence.h"')
    log("task0032/physical-schedule-replay.log", "80000 selector", "43314 prepared cadence")
    contains(TOOLS + "ramp-arithmetic-replay.cpp", '#include "../../Repetier/RampArithmetic.h"')
    log(
        "task0032/ramp-arithmetic-replay.log", "4500 boundary products", "1000000 wrap updates PASS"
    )
    # Earlier direct fixture still supplies the base of a generated source.
    contains(
        TOOLS + "current-direct-energy-replay.py",
        "current-stop-tail-replay.cpp",
        "current-direct-energy-cases.inc",
    )
    actual = ci.read("task0032/direct-energy-host/direct-energy-replay.cpp")
    assert actual.endswith(data[TOOLS + "current-direct-energy-cases.inc"])
    log(
        "task0032/direct-energy-host/" + BOARD + ".log",
        "57173 cases, 29698096 checked compare boundaries",
    )
    # The archived linked-decimal test still requires both Task0039 scripts
    # at module load. It takes integer tokens, not the float implementation.
    contains(
        TOOLS + "linked-decimal32.py",
        'runpy.run_path(str(ROOT/"tools/task0039-ascii-candidates.py"))["tokens"]()[0]',
    )
    contains(
        "tools/task0039-ascii-candidates.py",
        'M=runpy.run_path(str(ROOT/"tools/task0039-math-candidates.py"))',
        "def tokens():",
    )
    d, row = report("linked-decimal32")
    assert d["historicalTokens"] == len(row["historicalPerTokenCycles"]) == 191
    assert d["distinctCases"] == row["cases"] == 3437 and row["numericMismatches"] == 0
    _, row = report("linked-fastroot98")
    assert row["normalCases"] == 622 and row["numericMismatches"] == 0
    return {
        "rampPaths": 24,
        "priorRootMantissaParityCases": 16777216,
        "historicalIntegerTokens": 191,
        "decimalCases": 3437,
        "normalGeometryRootCases": 622,
        "retainedChecks": [
            "M400 endpoint and cancellation",
            "FIFO2 -75",
            "historical observer exclusion",
            "junction reference",
            "physical schedule",
            "ramp arithmetic",
            "direct stop fixture",
            "joint/slow E source spans",
        ],
    }


def main(root, arduino, native):
    data = selected(root)
    archive(arduino, CI)
    archive(native, NATIVE)
    with ZipFile(arduino) as ci, ZipFile(native) as alt:
        out = {
            "source": SHA,
            "board": BOARD,
            "selectedFiles": len(data),
            "bundle": bundle(ci, data),
            "sketch": headers(ci, alt, data),
            "host": host(ci, data),
            "checks": evidence(ci, data),
            "scope": "Selected consumers only. No deletion, release or workflow-completeness finding.",
        }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(
            "Require assertions and source checkout, Arduino #2995 ZIP, native #1431 ZIP"
        )
    main(*map(Path, sys.argv[1:]))
