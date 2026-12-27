"""Check the first Timer1 gate on complete Solo #2995 model traces.

Arguments: Arduino #2995 ZIP, the seven M400 route JSONs in any order,
hotend, both, binary and the four pause traces in 0,200,275,500 order.
Only the four pause traces are counted as V2 runs, avoiding duplication.
"""
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from solo_endpoint_audit import BOARD, CI_SHA, COMMIT, ELF, verify
from solo_endpoint_pause_check import inspect
from solo_endpoint_print_check import check
from solo_route_check import check as route_check


def bypass(archive):
    verify(archive, CI_SHA)
    with ZipFile(archive) as z:
        assert sha256(z.read(BOARD + "/build/Repetier.ino.elf")).hexdigest() == ELF
        irq = json.loads(z.read("task0032/irq-cpu.json"))
    assert irq["testedMerge"] == COMMIT
    row = irq["boards"][BOARD]["17"]
    gate, paths = row["pendingAdvanceGate"], row["admissionBoundaries"]
    assert row["states"] == 38254 and row["unresolvedAdmissionMaskedCycles"] == 0
    assert gate["gateEntry"] == "0xe7a0" and gate["gateStates"] == 1
    assert gate["abnormalBypassStates"] == 280
    assert not paths["includesVectorEntry"] and paths["entryToReturnWithoutAdmissionCycles"] == 296
    assert not any(reg == "EECR" for _, reg, _ in row["explicitSystemRegisterSites"])
    return paths["entryToReturnWithoutAdmissionCycles"] + 10


def entries(rows, bound):
    # The observer logs the whole interval from selection through RETI.
    # Remove all nested intervals as an additional independent check.
    other = sorted((s, end) for v, calls in rows.items() if v != "17" for _, s, *_, end in calls)
    assert all(s < e for s, e in other)
    assert all(e <= s for (_, e), (s, _) in zip(other, other[1:]))
    starts = [s for s, _ in other]
    own = []
    last = nested = 0
    for due, start, end in rows["17"]:
        assert last <= start < end and due <= start
        a, b = bisect_left(starts, start), bisect_left(starts, end)
        assert not a or other[a-1][1] <= start
        assert all(start < s < e < end for s, e in other[a:b])
        own.append(end - start - sum(e-s for s, e in other[a:b]))
        assert own[-1] > bound, (due, start, end, own[-1])
        nested += b - a
        last = end
    return len(own), min(own), nested


def run(archive, *paths):
    bound = bypass(archive)
    assert bound == 306
    for test in ({"17": [[1, 1, 307]]}, {"17": [[1, 1, 389]], "25": [[6, 9, 91]]}):
        try:
            entries(test, bound)
        except AssertionError:
            continue
        raise AssertionError("an interval equal to the bypass bound passed")
    results = {}
    identities = {}

    def add(name, d):
        assert name not in results and all(not x["terminal"] for x in d["states"])
        results[name] = entries(d["rows"], bound)
        identities[name] = sha256(json.dumps(d["rows"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    for p in paths[:7]:
        d = json.loads(p.read_bytes())
        route_check(d)
        add(d["mode"], d)
    assert set(results) == {"mesh", "level", "delayed", "blank", "corrupt", "stuck", "heated"}
    for mode, p in zip(("hotend", "both"), paths[7:9], strict=True):
        d = json.loads(p.read_bytes())
        check(d, mode)
        add(mode, d)
    reference = json.loads(paths[9].read_bytes())
    check(reference, "binary")
    for ms, p in zip((0, 200, 275, 500), paths[10:], strict=True):
        d = json.loads(p.read_bytes())
        inspect(d, ms, reference)
        add("V2-" + str(ms), d)
    digest = sha256(json.dumps(identities, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert digest == "adfdef8d50eb6d83a300af6591ec474c6e900deb70b40d75597ebe6eaa506149"
    print("ROWS", digest)
    print("TIMER1", results)
    print("ENTRIES", sum(x[0] for x in results.values()), "minOwn", min(x[1] for x in results.values()),
          "nested", sum(x[2] for x in results.values()), "bypassMax", bound, "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 16:
        raise SystemExit(__doc__)
    run(*map(Path, sys.argv[1:]))
