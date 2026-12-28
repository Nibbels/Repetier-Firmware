"""X44 #2995, let the old slot wait for E capacity or retry a Z step.

Repeat solo_tx_handoff with its same three inputs, then move back up
the case tree to the warm foreground. Keep TX resync possible by default.
"""
from functools import partial
from pathlib import Path
import sys

import solo_tx_handoff as handoff

chain, allowed = handoff.chain, handoff.allowed
PASS = handoff.moving.PASS


def qualify(residual, null, heating, results, times, tables, rows, prices, lower, curves,
            possible, active, returns, endings, gap, pending):
    _, warm, _, _ = results
    slots, fresh = times
    _, steady = tables
    _, _, recent = heating
    table = steady[1] | recent
    assert chain.counts(warm) == (659, 118, 409, 74)
    assert gap == 13 and len(residual) == 2

    def test(name, pairs, mode, expected, *, tx=84, earliest=1):
        times = endings.copy()
        for case in (mode, "enabled", "populated", "settled"):
            for p, (_, paths) in slots[case].items():
                assert all(t <= endings[p][j] for j, t in paths.items())
                times[p] = paths
        missing = chain.check(pairs, rows, prices, table, *fresh, times, gap, pending,
                              allowed=partial(allowed, tx=tx, earliest=earliest))
        assert all(bits & ~pairs[key] == 0 for key, bits in missing.items())
        counts = chain.counts(missing)
        print("TX_CAPACITY", name, tx, earliest, counts, "releaseProof=False", flush=True)
        assert counts == expected
        return missing

    # These are sibling calculations. They do not inherit the short-TOP
    # condition, the zero first remainder or the 521-clock spacing.
    both = test("both", warm, "unblocked", (97, 20, 45, 7))
    e = test("only_E", both, "no_z_retry", (45, 4, 30, 4))
    quick = test("no_retry", e, "no_retry", (10, 0, 7, 0))
    assert {p for p, q in e.keys()-quick.keys()} == {0xe7a6, 0xe7a8, 0x2d216}

    for tx, minimum, n in ((84, 1145, 520), (74, 1135, 480)):
        test("only_E", e, "no_z_retry", PASS, tx=tx, earliest=minimum)
        witness = test("only_E", e, "no_z_retry", (1, 0, 0, 0), tx=tx, earliest=minimum-1)
        assert {k: b.bit_count() for k, b in witness.items()} == {(0x2d216, 0xe438): n}

    late = test("both", both, "unblocked", (1, 0, 0, 0), earliest=2531)
    assert {k: b.bit_count() for k, b in late.items()} == {(0xe7a8, 0xe438): 10}
    test("both", both, "unblocked", PASS, tx=74, earliest=2467)
    witness = test("both", both, "unblocked", (1, 0, 0, 0), tx=74, earliest=2466)
    assert {k: b.bit_count() for k, b in witness.items()} == {(0xe7a8, 0xe438): 1}




if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    handoff.run(*(Path(x).resolve() for x in sys.argv[1:]), follow=qualify)
