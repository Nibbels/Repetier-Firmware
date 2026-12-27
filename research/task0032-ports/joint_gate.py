"""Reproduce the two-opening Solo experiment in a disposable build directory.

Inputs: clean #2992 source, reference Arduino ZIP, pinned arduino-cli.
No port or upload. Do not retain the experimental firmware as a deliverable.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import joint_extra

BOARD = "RF2000-X44"
SHA = "357988099d0d52480b8ea785bb44b8549069eb46"
ARCHIVE = "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
PINS = {
    "Repetier/HAL.cpp": "0e5f9d55dcf20f7d33079ef801d439f91f58b1198e1da12231a6beea5b31fa1a",
    "tools/task0034/irq-mask-cfg.py": "06c5900297c90bb5762bb684d2737e049b495a54926c6c9b687dc142ec21ec6b",
    "tools/task0034/test-timer1-exclusion.py": "3ce7c4b5e5dbade2ee86dbb5cd92de38ecf22a93e22348afabdf57fa2eb94e40",
}


def prepare(source, root):
    for directory in ("tools", "Repetier"):
        shutil.copytree(source / directory, root / directory)
    hal = root / "Repetier/HAL.cpp"
    old = r'asm volatile("sei\n\tnop\n\tcli" ::: "memory");'
    new = r'asm volatile("sei\n\tnop\n\tnop\n\tcli" ::: "memory");'
    text = hal.read_text()
    start = text.index("ISR(TIMER1_COMPA_vect) {")
    assert text.index(old, start) == text.index("asm volatile(", start)
    hal.write_text(text[:start] + text[start:].replace(old, new, 1))
    # Adapt the exact reference graph checker in the temporary tree only.
    # Reject either missing two-NOP window, side entrances, or a gap
    # between the first CLI and its exclusive E recheck.
    for name in ["irq-mask-cfg.py", "test-timer1-exclusion.py"]:
        p = (root / "tools/task0034") / name
        s = (source / "tools/task0034" / name).read_text()
        if name.startswith("irq"):
            s = s.replace("timer.count(idle_source) == 1", "timer.count(idle_source) == 2")
            s = s.replace(
                "timer.index(\n        idle_source)", "timer.rindex(\n        idle_source)"
            )
            start = s.index("    first = r'asm volatile(")
            end = s.index("    reached = ", start)
            s = (
                s[:start]
                + '    assert timer.index(idle_source)==timer.index("asm volatile(")\n'
                + s[end:]
            )
            s = s.replace("    def check_gate(nops):", "    def check_gate(nops, *, first=False):")
            s = s.replace("        if nops == 1:", "        if nops == 2:")
            s = s.replace(
                "            # Other motion paths may use SEI/NOP/CLI inside called\n            # functions. Require the first opening of the ISR itself.",
                "            # Distinguish the first ISR opening from the later idle\n            # correction window. Both admit two complete selections.\n            assert len(cmp_sites)==2",
            )
            s = s.replace("if pc in entry]", "if (pc in entry)==first]")
            s = s.replace(
                "    site=check_gate(1)\n    seq=[site,site+2,site+4]\n    after=site+6",
                "    site=check_gate(2, first=True)\n    seq=[site,site+2,site+4,site+6]\n    after=seq[-1]+2",
            )
            s = (
                s.replace("seq[2]+2", "seq[-1]+2")
                .replace("{seq[2]}", "{seq[-1]}")
                .replace("==seq[2]:", "==seq[-1]:")
            )
        else:
            s = s.replace(
                '("first_nop", "nop"), ("first_cli", "cli"),',
                '("first_nop", "nop"),\n            ("second_nop", "nop"), ("first_cli", "cli"),',
            ).replace("ops.insert(4,", "ops.insert(5,")
            s = s.replace(
                'dict(omit="first_nop"),',
                'dict(omit="second_nop"), dict(extra=("dispatch", "second_nop")),\n            dict(change={"second_nop":"sei"}), dict(omit="first_nop"),',
            )
            s = s.replace(
                '        self.assertEqual(report["pendingGateThroughNopUpperCycles"], 2)',
                '        self.assertEqual(len(report["gateInstructions"]), 4)\n        self.assertEqual(report["pendingGateThroughNopUpperCycles"], 2)',
            )
        p.write_text(s)
    for name, pin in PINS.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == pin, name


def check(old, new):
    def values(r):
        q = r["conditionalOwnCpuBudget"]
        assert q["closedConditionalGraph"] and not q["includesNestedIrqTime"]
        gate = r["pendingAdvanceGate"]
        assert gate["entryBeforeGateUpperCycles"] == 390
        assert gate["pendingGateThroughNopUpperCycles"] == 2
        assert gate["bodyToPendingAdmissionUpperCycles"] == 392
        assert gate["resumePaths"]["afterLower"]["firstCliToPendingAdmission"] == 11
        assert r["stackBytesIncludingPc"] == 103
        assert r["acyclicAdmissionMaskedBodyCycles"] == 1378
        assert not r["maskedDelayReturnChains"] and r["selfMask"]["writes"]
        return (
            q["bodyUpperCyclesByAssumedMaxGroup"]["1"],
            r["cumulativeAdmission"]["maxOwnClocksByOpenInstructionCount"][:3],
        )

    assert values(old) == (12923, [1378, 1771, 1868])
    assert values(new) == (12924, [1378, 1475, 1772])
    assert new["pendingAdvanceGate"]["gateInstructions"] == [
        "0x292a2",
        "0x292a4",
        "0x292a6",
        "0x292a8",
    ]
    print("GATE", values(old), values(new), "releaseProof=False")


def main(source, archive, cli):
    assert (
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip() == SHA
    )
    assert not subprocess.check_output(
        ["git", "status", "--porcelain", "--", "Repetier", "tools"], cwd=source
    )
    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == ARCHIVE
    with ZipFile(archive) as z:
        old = json.loads(z.read("task0032/irq-cpu.json"))["boards"][BOARD]["17"]
    os.environ.update(TZ="UTC", SOURCE_DATE_EPOCH="1798308000")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "candidate"
        out = Path(work) / "output"
        out.mkdir()
        prepare(source, root)
        tools = root / "tools"
        cfg = tools / "task0034"
        sys.path.insert(0, str(cfg))
        subprocess.run([sys.executable, cfg / "test-timer1-exclusion.py"], check=True)
        spec = importlib.util.spec_from_file_location("solo_build", tools / "task0003-baseline.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        stats = mod.build_p0_candidate(out, cli, BOARD, mod.TARGETS[BOARD])
        assert stats["flash_bytes"] == 247950
        assert stats["recovery_verification"]["padding_bytes"] == 256
        assert stats["renewal_bound"] == dict(
            timer3_cycles=230,
            timer5_cycles=80,
            lease_leaf_cycles=135,
            guard_cycles=1024,
            clock_hz=16000000,
        )
        joint_extra.local_root = out
        joint_extra.data()

        class Local:
            def read(self, name):
                return (out / name).read_bytes()

        inv = runpy.run_path(str(cfg / "irq-mask-cfg.py"))["inventory"]
        new = inv(Local(), BOARD, timer1_budget=True)[17]
        check(old, new)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(
            "Supply #2992 source, Arduino archive and arduino-cli with assertions enabled"
        )
    main(*(Path(v).resolve() for v in sys.argv[1:]))
