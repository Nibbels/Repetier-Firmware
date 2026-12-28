"""X44 #2995, conditional timing for every observed G1 credit window.

Same five inputs as solo_tx_arrivals_check. No use of exact A times,
the free marker, the number of unacknowledged lines or measured ISR costs
to shorten the interrupt budgets after each start.
"""
from collections import Counter
from pathlib import Path
import sys

import solo_tx_arrivals_check as observed
import solo_tx_drain as drain
import solo_tx_sender as sender

inside = drain.inside
spacing = drain.chain.spacing


def qualify(binary, folder, offsets, *args):
    credits = observed.check(binary, folder, *args)
    sender.check(folder, credits)
    rows, prices, lower, curves, possible, active, returns, endings, gap, pending = args[7:]
    assert offsets.keys().isdisjoint(lower) and gap == 13
    families = Counter()
    early_flags = 0
    common = inside.FULL
    total = 0
    for start, (pc, fg, o, b, a, i, count) in credits.items():
        assert 1 <= o <= 16384 and 1 <= b <= 4096 and (o+64-b) % 4096 == 0
        assert possible[0].get(fg, 8)+lower.get(pc, 7) > 7
        # Older unconditional upper envelopes from solo_tx_spacing are
        # sufficient at both NOPs. Include all candidate early returns,
        # later Timer1 entries and a possible saved remainder.
        seq = rows[pc]
        if pc in lower:
            assert pc == 0xe7a4 and fg in (0x3643a, 0x710c)
            suffix = spacing.profile(curves[fg], active, returns, gap, pending)
            seq = tuple(max([x]+[t+suffix[j-k] for k, t in endings[pc].items() if k <= j])
                        for j, x in enumerate(seq))
        offset = offsets.get(pc, 0)
        if offset:
            assert pc == 0x312c6 and offset == 1
        passed = inside.cover(seq, offset, prices)
        assert passed & (1 << (o-1))
        if min(b, o) < 1532:
            early_flags += 1
            assert passed == inside.FULL
        families[passed.bit_count()] += 1
        common &= passed
        total += count
        print("TX_CREDIT", start, hex(pc), hex(fg), i, count, b, o, passed.bit_count(), flush=True)
    assert total == 1008 and early_flags == 5 and families == {16384: 11, 15044: 2, 13520: 1}
    assert common == inside.region(701, 701) and common.bit_count() == 13520
    print("TX_CREDIT_ALL", len(credits), total, common.bit_count(), "releaseProof=False", flush=True)
    return common


def run(root, observer, archive, binary, folder):
    drain.run(root, observer, archive, follow=lambda *args: qualify(binary, folder, *args))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
