"""X44 #2995, bound pre-RETI selections by the active Timer1 prefix.

Three arguments as in solo_tx_capacity. Reuse its inputs and hypotheses.
"""
from functools import partial
from pathlib import Path
import sys

import solo_tx_capacity as capacity

chain, allowed = capacity.chain, capacity.allowed
PASS = capacity.PASS


def combine(slots, endings, *names):
    inside, costs = {}, endings.copy()
    for name in names:
        for p, (ticks, paths) in slots[name].items():
            assert p not in inside
            assert all(t <= endings[p][j] for j, t in paths.items())
            inside[p], costs[p] = ticks, paths
    return inside, costs


def qualify(residual, null, heating, results, times, tables, rows, prices, lower, curves,
            possible, active, returns, endings, gap, pending):
    broad, warm, _, _ = results
    slots, fresh = times
    merged, steady = tables
    recent = steady[1] | heating[2]
    assert len(broad) == 868 and len(warm) == 659 and gap == 13
    assert slots["unblocked"][0xe7a8][0][0] == 201 and rows[0xe7a8][0] == 619

    def test(name, pairs, table, profiles, expected, *, tx=84, earliest=1):
        inside, costs = profiles
        missed = chain.check(pairs, rows, prices, table, *fresh, costs, gap, pending,
                             allowed=partial(allowed, tx=tx, earliest=earliest), prefixes=inside)
        assert all(bits & ~pairs[key] == 0 for key, bits in missed.items())
        counts = chain.counts(missed)
        print("TX_PREFIX", name, tx, earliest, counts, sum(b.bit_count() for b in missed.values()),
              "releaseProof=False", flush=True)
        assert counts == expected
        return missed

    base = combine(slots, endings, "base")
    wide = test("general", broad, merged, base, (845, 114, 572, 74))
    regular = test("steady", warm, steady[1], base, (641, 114, 409, 74))
    assert all(bits & ~wide[key] == 0 for key, bits in regular.items())
    pairs = regular
    for name, counts, limit, pc, n in (
            ("unblocked", (80, 16, 45, 7), 1369, 0x2d216, 284),
            ("no_z_retry", (40, 4, 30, 4), 1145, 0x2d216, 520),
            ("no_retry", (10, 0, 7, 0), 1090, 0xe7f6, 300)):
        profiles = combine(slots, endings, name, "enabled", "populated", "settled")
        pairs = test(name, pairs, recent, profiles, counts)
        for tx in (84, 74):
            first = limit-(84-tx)
            test(name, pairs, recent, profiles, PASS, tx=tx, earliest=first)
            witness = test(name, pairs, recent, profiles, (1, 0, 0, 0), tx=tx, earliest=first-1)
            assert {k: b.bit_count() for k, b in witness.items()} == {(pc, 0xe438): n-4*(84-tx)}
    return wide, regular, pairs


def run(root, observer, archive, *, follow=None):
    def collect(*args):
        capacity.qualify(*args)
        result = qualify(*args)
        if follow is not None:
            follow(result, *args)
    capacity.handoff.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
