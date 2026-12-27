"""Compare the local Solo witnesses with the #2992 archive used for joint_build.

After joint_motion.py host, advance, energy and bounds have completed, run
    python3 "$R/joint_motion_compare.py" "$NEW" "$AUTO" .
The last argument is the directory of host.json, advance.json, energy.json
and bounds.json. This compares finite cases, without release authority.
"""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from joint_build import BOARD, CANDIDATE
from joint_gate import ARCHIVE


def compare(z, host, advance, energy, bounds):
    def old(stem):
        return json.loads(z.read("task0032/" + stem + ".json"))["boards"][BOARD]

    for key, stem in (("advance", "advance-potential-replay"), ("physical-schedule-replay", "physical-schedule-replay")):
        assert host[key] == z.read("task0032/" + stem + ".log").decode().strip()
    prior = old("advance-service")
    assert prior["pendingAdmission"] == bounds["response"]["primary"]["admission"]
    for key in ("ownInvocationUpperCycles", "minimumOwnBodyCycles", "flagToNextUnchangedEqualityCycles"):
        assert prior[key] == bounds[key]
    flag = "flagToRearmOrDisarmUpperCycles"
    assert prior[flag] == bounds["response"]["primary"][flag] == 4231
    assert bounds["response"]["pricedEeprom"][flag] == 4234
    before, after = old("linked-transport"), advance["transport"]
    for key in ("rx", "udre", "rx_max_cycles", "udre_max_cycles"):
        assert before[key] == after[key]
    for key in ("budget", "repeated_poll_cycles", "no_progress_active_cycles", "masked_full_ring_entry_to_ret_cycles"):
        assert before["writer"][key] == after["writer"][key]
    assert all([p["cycles"] for p in row["paths"]] == [115, 106]
               for row in (old("compare-tail"), advance["compareTail"]))
    print("Conditional Timer0 response, Timer1 tails and transport costs unchanged")
    ref = old("linked-energy")

    def check(left, right, count, cycles, preserved):
        assert len(left) == len(right) == count
        for was, now in zip(left, right):
            for key in preserved.split():
                assert was[key] == now[key], (key, was[key], now[key])
            assert now[cycles] == was[cycles] + 2

    check(ref["paths"], energy["paths"], 29, "max_cycles",
          "delta rate start acceleration stop_after panel negative cancelWaitAt calls pulses "
          "max_mask short_gaps high_min dir_setup_min dir_edges stack_bytes")
    low_growth = []
    for was, now in zip(ref["paths"], energy["paths"]):
        assert was["low_min"].keys() == now["low_min"].keys()
        low_growth.extend(now["low_min"][axis] - v for axis, v in was["low_min"].items())
    assert sorted(low_growth) == [2] * 16 + [4] * 2 + [8] * 4
    check(ref["queueEnergy"], energy["queueEnergy"], 5, "maxCycles",
          "delta maximum acceleration initialScale paused calls waits restarts maxMask stack")
    check(ref["queueJoins"], energy["queueJoins"], 5, "maxCycles",
          "mode joined calls nominalExit nominalEntry")
    check(ref["senseOffset"]["cases"], energy["senseOffset"]["cases"], 13, "ownCycles",
          "case stackBytes maximumObservedMaskCycles physicalPulses")
    print("29 direct, 5 queued, 5 joins and 13 SenseOffset rows each add two own cycles")
    print("Sampled direct high minima unchanged, low minima grew by 2, 4 or 8 cycles, releaseProof=False")


def main(archive, auto, directory):
    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == ARCHIVE
    digest = hashlib.sha256((auto / BOARD / "build/Repetier.ino.elf").read_bytes()).hexdigest()
    assert digest == json.loads((auto / "stats.json").read_text())["elf_sha256"]
    reports = []
    for name in ("host", "advance", "energy", "bounds"):
        r = json.loads((directory / (name + ".json")).read_text())
        assert r["board"] == BOARD and r["candidate"] == CANDIDATE and r["mode"] == name
        assert r["elfSha256"] == digest and r["releaseProof"] is False
        reports.append(r["results"])
    with ZipFile(archive) as z:
        compare(z, *reports)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("Supply #2992 archive, auto build and report directory with assertions enabled")
    main(*(Path(v).resolve() for v in sys.argv[1:]))
