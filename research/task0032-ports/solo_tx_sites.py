"""X44 #2995, project the pending-compare remainder onto foreground PCs.

Same three inputs as solo_tx_spacing. Reuse its prefix and foreground
checks. Classify addresses only, no exclusion by function or operating mode.
"""
from collections import Counter
from functools import cache
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_tx_spacing as spacing


def project(archive, rows, prices, lower, curves, possible, active, returns, endings, gap, pending):
    grid, phase = spacing.fresh.grid, spacing.fresh.phase
    with ZipFile(archive) as z:
        symbols = z.read("RF2000-X44/symbols.txt").decode().splitlines()
    assert "00009034 00000dbe T Commands::serviceStrainGauge()" in symbols
    limits = (12, 73, 185, 186, 870, 872, 874)
    selected = {p: spacing.profile(r, active, returns, gap, pending) for p, r in curves.items()
                if any(a > b for a, b in zip(r, limits, strict=True))}
    assert len(selected) == 319
    assert len(lower) == 56 and gap == 13
    parts = grid.geometry()
    def guard(k):
        return phase.FULL ^ (phase.visible(2, k-1) | phase.visible(4, k-1))
    common, quiet = guard(1532), guard(2531)

    @cache
    def allowed(t):
        return sum(region & grid.allowed(t, b) for region, b in zip(parts, prices, strict=True))

    by_pc, residual = Counter(), Counter()
    missing = set()
    for pc in lower:
        for p, row in selected.items():
            seq = tuple(max([x] + [ticks + row[i-j] for j, ticks in endings[pc].items() if j <= i])
                        for i, x in enumerate(rows[pc]))
            bits = allowed(seq)
            if bits & common != common:
                missing.add((pc, p))
                by_pc[p] += 1
                residual[p] += int(bits & quiet != quiet)
    assert set(by_pc) == selected.keys()
    assert (sum(by_pc.values()), sum(residual.values())) == (1626, 830)
    dms = sorted(p for p in by_pc if 0x9034 <= p < 0x9034+0xdbe)
    assert (len(dms), sum(by_pc[p] for p in dms), sum(residual[p] for p in dms)) == (31, 197, 98)
    focus = [0x93aa, 0x9d1e, 0x91e0, 0x92aa]
    assert set(sorted(dms, key=by_pc.get, reverse=True)[:4]) == set(focus)
    assert [(by_pc[p], residual[p], curves[p][0]) for p in focus] == [
        (14, 12, 453), (13, 10, 244), (12, 11, 341), (12, 11, 352)]
    for p in dms:
        print("TX_STRAIN", hex(p), by_pc[p], residual[p], *curves[p][:4])
    print("TX_SITE_TOTAL", len(by_pc), len(dms), 197, 98, "releaseProof=False", flush=True)
    return missing


def run(root, observer, archive, *, follow=None):
    original = spacing.combine
    def collect(*args):
        original(*args)
        missing = project(archive, *args)
        if follow is not None:
            follow(missing, *args)
    with patch.object(spacing, "combine", collect):
        spacing.run(root, observer, archive)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
