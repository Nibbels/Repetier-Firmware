#!/usr/bin/env python3
"""Bind the queue-tail RX counterexample to the reachable BedMesh ECMP domain."""
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

from g1_cost_partition import verify_case_coverage

UNITS = 1 << 23
MAX_RATIO = 419430
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")


def require_source(z, board):
    root = board + "/build/sketch/"
    layers = z.read(root + "PrintLayers.h").decode()
    bed = z.read(root + "BedCompensation.h").decode()
    ecmp = z.read(root + "ExtrusionCompensation.h").decode()
    assert "static constexpr int32_t fadeMultiplier = 20;" in layers
    assert "(meshMaxSteps - meshMinSteps) * fadeMultiplier" in layers
    assert "float(riseSteps) / float(spanSteps)" in bed
    assert "float(uint64_t(uint32_t(rise)) * overlap)" in bed
    assert "float(uint64_t(fadeSpan) * layerSpan)" in bed
    assert "static constexpr Units unitsPerStep = INT32_C(8388608);" in ecmp
    assert "if (ratio >= 1.0f)" in ecmp
    assert "return lroundf(ratio * float(unitsPerStep));" in ecmp
    assert "remainder_ += ratio;" in ecmp
    assert "remainder_ += forward ? -unitsPerStep : unitsPerStep;" in ecmp


def clean_rx(rows, ratio, expected_rows, expected_bytes):
    assert len(rows) == expected_rows
    assert {row["ratioUnits"] for row in rows} == {ratio}
    offered = sum(row["actualRx"]["offeredFrames"] for row in rows)
    read = sum(row["actualRx"]["udrReads"] for row in rows)
    lost = sum(len(row["actualRx"]["lostByteIds"]) for row in rows)
    assert (offered, read, lost) == (expected_bytes, expected_bytes, 0)
    assert all(row["actualRx"]["fifo2Certificate"]["sufficient"] for row in rows)
    return offered


def main(path):
    assert sha256(path.read_bytes()).hexdigest() == os.environ["DIGEST"]
    with ZipFile(path) as z:
        summary = json.loads(z.read("summary.json"))
        assert summary["sha"] == os.environ["MERGE"] and not summary["failures"]
        host = z.read("host/bed-mesh.txt").decode()
        assert "96000 legacy-padded vs measured-only integer interpolation comparisons" in host
        data = json.loads(z.read("task0032/linked-advance-debt.json"))
        assert data["candidate_sha"] == summary["sha"] and set(data["boards"]) == set(BOARDS)

        # Valid normalized mesh depth is within its relief. The automatic fade
        # is exactly 20 reliefs high, including the crossing formula's overlap
        # factor <= 1. The rounded Q23 ratio is therefore at most MAX_RATIO.
        # Nonzero integer conversion inputs and their quotients are in
        # the normal binary32 range. Include two conversions and division
        # under round-to-nearest before the exact power-of-two scaling.
        u = Fraction(1, 1 << 24)
        upper = Fraction(UNITS, 20) * (1 + u)**2 / (1 - u)
        assert upper < MAX_RATIO + Fraction(1, 2)
        assert round(UNITS / 20) == MAX_RATIO
        assert MAX_RATIO * 20 < UNITS
        # For every valid incoming remainder, 20 consecutive same-sign steps can
        # add at most one ECMP step. The synthetic every-step load is outside
        # this source-bound domain.
        assert (UNITS - 1) + 20 * MAX_RATIO < 2 * UNITS

        for board in BOARDS:
            require_source(z, board)
            rows = data["boards"][board]
            max_bytes = clean_rx(rows["nestedRxCases"], MAX_RATIO, 6, 576)
            # Require both OCR modes and all ADS/TX tie outcomes using
            # the candidate's existing, separately mutation-tested gate.
            wire = rows["jointSustainedRxCases"]
            assert verify_case_coverage("jointSustainedRxCases", wire)
            assert all(row["actualRx"]["offeredFrames"] == 1728 for row in wire)
            sustained_rows = len(wire)
            sustained_bytes = 1728 * sustained_rows
            wire_bytes = clean_rx(rows["jointSustainedRxCases"], 0,
                                  sustained_rows, sustained_bytes)
            print(board, "ECMP<5% one-extra-per-20", max_bytes,
                  "max-domain bytes and", wire_bytes, "20k-wire bytes, no loss",
                  "releaseProof=False")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    main(Path(sys.argv[1]))
