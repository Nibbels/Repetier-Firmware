#!/usr/bin/env python3
"""Compare already captured canonical CU-028 baseline/candidate evidence.

Inputs: extracted firmware-evidence directories for two exact tested commits.
The source-diff/qualification review and all other canonical/native gates
remain mandatory; this is not a release or whole-system timing certificate.
"""
import argparse
import json
from pathlib import Path

BOARDS = {"RF1000": 1, "RF2000": 2, "RF2000v2": 2, "RF2000-X44": 1}


def load(root, name):
    return json.loads((root / name).read_text())


def evidence(root, expected_sha):
    summary = load(root, "summary.json")
    advance = load(root, "advance-service.json")
    motion = load(root, "task0032/tool-motion-linked.json")
    assert summary["sha"] == advance["testedMerge"] == motion["candidate_sha"] == expected_sha
    assert summary["build_profile"] == "standard-recovery" and not summary["failures"]
    assert set(summary["targets"]) == set(advance["boards"]) == set(motion["images"]) == set(BOARDS)
    for board in BOARDS:
        assert (summary["targets"][board]["elf_sha256"] ==
                advance["boards"][board]["elfSha256"] == motion["images"][board]["elfSha256"])
    return summary, advance, motion


def indexed(rows, fields):
    result = {tuple(row[field] for field in fields): row for row in rows}
    assert len(result) == len(rows)
    return result


def compare(base, candidate):
    old, oa, om = base
    new, na, nm = candidate
    regressions, resources, timing = [], {}, []

    def delta(label, before, after, direction=1):
        assert type(before) is type(after) is int
        diff = after - before
        if diff * direction > 0:
            regressions.append(label)
        timing.append(dict(case=label, before=before, after=after, delta=diff))

    for board, tools in BOARDS.items():
        b, c = old["targets"][board], new["targets"][board]
        r = resources[board] = {field: c[field] - b[field]
                               for field in ("flash_bytes", "global_sram_bytes")}
        # The object saving is checked separately against the independent DWARF
        # oracle. A whole-image SRAM saving must not be offset elsewhere.
        if r["global_sram_bytes"] > -tools:
            regressions.append(board + "/global SRAM")
        if r["flash_bytes"] > 0:
            regressions.append(board + "/flash")
        b, c = oa["boards"][board], na["boards"][board]
        for field in ("ownInvocationUpperCycles", "flagToRearmOrDisarmUpperCycles"):
            delta(board + "/E upper bound/" + field, b[field], c[field])
        for field in ("pendingToSelectionUpperCycles",):
            delta(board + "/E admission upper bound/" + field,
                  b["pendingAdmission"][field], c["pendingAdmission"][field])
        keys = ("intervalTicks", "windowCycles")
        first = indexed(b["responseLimitedExamples10ms"], keys)
        second = indexed(c["responseLimitedExamples10ms"], keys)
        assert first.keys() == second.keys() and first
        for key in first:
            delta(f"{board}/E service lower bound/{key}", first[key]["completePulseLower"],
                  second[key]["completePulseLower"], direction=-1)

    for collection, keys, calls in (
        ("directCases", ("board", "selectedTool", "feed", "configuredJerk"),
         ("initializer", "idempotentInitializer", "prepare", "startup", "arm")),
        ("resetCases", ("board",), ("initial", "transition", "idempotent")),
    ):
        first, second = indexed(om[collection], keys), indexed(nm[collection], keys)
        assert first.keys() == second.keys() and first
        for key in first:
            for call in calls:
                for field in ("cycles", "stackBytes"):
                    delta(f"{collection}/{key}/{call}/{field}",
                          first[key][call][field], second[key][call][field])
            if collection == "directCases":
                for field in ("before", "after", "profile", "effectiveJerk",
                              "firstArmedDelay", "physicalInterval", "physicalAxisFeed"):
                    assert first[key][field] == second[key][field], (key, field)
                delta(f"{collection}/{key}/stop/max isolated vector cycles",
                      first[key]["stopBeforeFirstStep"]["maximumVectorCycles"],
                      second[key]["stopBeforeFirstStep"]["maximumVectorCycles"])
    assert om["pressureOnlyWakeCases"] == nm["pressureOnlyWakeCases"]
    return dict(baseline=old["sha"], candidate=new["sha"], resources=resources,
                timing=timing, requiresReview=regressions,
                scope="Isolated linked motion samples and conditional E bounds; "
                      "full IRQ/thermal/stack and exact source-diff review remain mandatory")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--baseline-sha", required=True)
    p.add_argument("--candidate-sha", required=True)
    a = p.parse_args()
    assert a.baseline_sha != a.candidate_sha
    result = compare(evidence(a.baseline, a.baseline_sha),
                     evidence(a.candidate, a.candidate_sha))
    print(json.dumps(result, indent=2))
    return bool(result["requiresReview"])


if __name__ == "__main__":
    raise SystemExit(main())
