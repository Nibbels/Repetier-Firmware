"""Reproduce the two local RF2000-X44 diagnostics without a fixed linker script.

Use a fresh output directory outside both checkouts. No device I/O.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import joint_auto
import joint_extra
import joint_gate

BOARD = joint_gate.BOARD
CANDIDATE = "d2be5cec649a1002d8c705218560e2c287bae441"


def classes(timer):
    proof = timer["conditionalOwnCpuBudget"]
    assert proof["closedConditionalGraph"] and not proof["includesNestedIrqTime"]
    assert proof["pathBudget"]["closedConditionalPaths"]
    rows = proof["pathBudget"]["byAssumedMaxGroup"]["1"]["classes"]
    result = {tuple(sorted(row["visitedLinkedWork"])): (
        row["bodyUpperCycles"], row["admissionBlockedBodyUpperCycles"]) for row in rows}
    assert len(result) == len(rows) == 4404
    return result


def compare(before, after):
    base, current = classes(before), classes(after)
    assert current.keys() == base.keys()
    assert all(current[key] == (own+2, masked) for key, (own, masked) in base.items())
    gate = after["pendingAdvanceGate"]
    assert gate["gateEntry"] == "0x955c"
    assert gate["entryBeforeGateUpperCycles"] == 390
    assert gate["pendingGateThroughNopUpperCycles"] == 2
    assert gate["bodyToPendingAdmissionUpperCycles"] == 392
    assert gate["resumePaths"]["afterLower"]["firstCliToPendingAdmission"] == 11
    assert after["stackBytesIncludingPc"] == 103
    assert after["acyclicAdmissionMaskedBodyCycles"] == 1378
    assert not after["maskedDelayReturnChains"] and after["selfMask"]["writes"]
    assert after["conditionalOwnCpuBudget"]["bodyUpperCyclesByAssumedMaxGroup"] == {"1": 12925}
    key = "maxOwnClocksByOpenInstructionCount"
    assert after["cumulativeAdmission"][key][:4] == [1378, 1475, 1476, 1773]
    for axis in ("X", "XY"):
        assert before["settledQueueCumulativeAdmission"][axis][key][:4] == [899, 1292, 1293, 1293]
        assert after["settledQueueCumulativeAdmission"][axis][key][:4] == [899, 900, 901, 1294]


def evaluate(root, archive, out, stats, three):
    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == joint_gate.ARCHIVE
    with ZipFile(archive) as z:
        old = json.loads(z.read("task0032/irq-cpu.json"))["boards"][BOARD]["17"]
    assert stats["flash_bytes"] == (247952 if three else 247950)
    assert stats["global_sram_bytes"] == 5594
    assert stats["recovery_verification"]["padding_bytes"] == 256
    assert stats["recovery_verification"]["boot_replay"]["cases"] == 36
    assert stats["renewal_bound"] == dict(timer3_cycles=230, timer5_cycles=80,
                                        lease_leaf_cycles=135, guard_cycles=1024, clock_hz=16000000)
    module = joint_auto if three else joint_extra
    module.local_root = out
    module.data()
    if three:
        linker = (out / BOARD / "avr6-recovery.x").read_bytes()
        assert hashlib.sha256(linker).hexdigest() == "1e0d2be192d00dede078488b4473740b5c55fa1e6bf3977326802d0701bf6239"

    class Local:
        def read(self, name):
            return (out / name).read_bytes()

    cfg = root / "tools/task0034"
    sys.path.insert(0, str(cfg))
    inventory = runpy.run_path(str(cfg / "irq-mask-cfg.py"))["inventory"]
    linked = inventory(Local(), BOARD, timer1_budget=True)
    if three:
        compare(old, linked[17])
    else:
        joint_gate.check(old, linked[17])
    (out / "irq.json").write_text(json.dumps(linked, indent=2))
    print("AUTOMATIC", BOARD, "openings", 3 if three else 2, "releaseProof=False")


def build(source, archive, cli, out):
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    assert sha in (joint_gate.SHA, CANDIDATE)
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "Repetier", "tools"],
                                       cwd=source)
    assert source not in out.parents and not out.exists()
    out.mkdir()
    os.environ.update(TZ="UTC", SOURCE_DATE_EPOCH="1798308000")
    with tempfile.TemporaryDirectory() as work:
        root = source
        if sha == joint_gate.SHA:
            root = Path(work) / "two"
            joint_gate.prepare(source, root)
        tools = root / "tools"
        subprocess.run([sys.executable, tools / "task0034/test-timer1-exclusion.py"], check=True)
        spec = importlib.util.spec_from_file_location("solo_build", tools / "task0003-baseline.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        stats = mod.build_p0_candidate(out, cli, BOARD, mod.TARGETS[BOARD])
        (out / "stats.json").write_text(json.dumps(stats, indent=2))
        evaluate(root, archive, out, stats, sha == CANDIDATE)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("Supply #2992 or candidate checkout, #2992 archive, arduino-cli, new output")
    build(*(Path(v).resolve() for v in sys.argv[1:]))
