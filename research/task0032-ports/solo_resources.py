"""Repeat the stack or lease walks on the original Solo archive.

python3 -B solo_resources.py stack SOURCE CI2994 CI2992 stack.json
python3 -B solo_resources.py lease SOURCE CI2994 CI2992 lease.json

The official P0 checks are evaluated in solo_archive.py. These two
diagnostics independently price the actual build, without changing
ownership, review status or thresholds in any production checker.
"""
import json
from pathlib import Path
import sys
from zipfile import ZipFile, Path as Member

import joint_lease
import joint_stack
from solo_archive import BOARD, INPUTS, OLD_ZIP, TEST, file_sha, fingerprint, sha
from solo_compare import CI_SHA


def run(mode, source, archive, reference, output):
    assert file_sha(archive) == CI_SHA and file_sha(reference) == OLD_ZIP
    cfg = source / "tools/task0034"
    assert fingerprint(cfg.glob("*.py")) == INPUTS[TEST][0]
    sys.path[:0] = [str(source / "tools/task0032"), str(cfg)]
    import linked_structure

    with ZipFile(archive) as c:
        assert len(c.namelist()) == len(set(c.namelist()))
        summary = json.loads(c.read("summary.json"))
        report = json.loads(c.read("a73-linked.json"))
        assert summary["sha"] == report["merge"] == TEST and not summary["failures"]
        assert not report["releaseProof"]
        c.cfg = cfg
        c.stats = summary["targets"][BOARD]
        row = report["boards"][BOARD]
        c.irq = row["interrupts"]
        c.elf = Member(c, BOARD + "/build/Repetier.ino.elf")
        c.digest = sha(c.elf.read_bytes())
        assert c.digest == c.stats["elf_sha256"] == row["hashes"]["build/Repetier.ino.elf"]
        assert c.digest not in linked_structure.IMAGES[BOARD]
        assert linked_structure.inventory(BOARD, {int(k): v for k, v in c.irq.items()})
        if mode == "stack":
            result = joint_stack.walk(c)
            assert result["startup"] == row["crt"]
            assert result["contextualBytes"] == row["foreground"]["diagnosticBytes"]
            assert result["nestedBytes"] == row["conditionalInterruptBytes"]
            assert result["contextualFreeBytes"] == row["conditionalFreeBytes"]
            print("Margin", result["conservativeFreeBytes"], "bytes", flush=True)
        else:
            assert mode == "lease"
            result = joint_lease.walk(c, reference)
            assert result["gpio"] == row["leaseGpio"]
            assert result["response"]["primary"] == row["conditionalLeaseResponse"]
            assert "verified" not in result["progressDiagnostic"]
            assert dict(verified=True, **result["progressDiagnostic"]) == row["progressGrantDiagnostic"]
            print("Lease", result["response"]["pricedEeprom"]["fromCompareEqualityCycles"],
                  "cycles", flush=True)
        with output.open("x") as f:
            json.dump(dict(board=BOARD, commit=TEST, elf=c.digest, archive=CI_SHA,
                           mode=mode, results=result, releaseProof=False), f, indent=2)
            f.write("\n")
    print("SOLO_RESOURCES", mode, "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6 or sys.argv[1] not in ("stack", "lease"):
        raise SystemExit("Supply stack or lease, SOURCE, CI2994, CI2992, output")
    run(sys.argv[1], *(Path(p).resolve() for p in sys.argv[2:]))
