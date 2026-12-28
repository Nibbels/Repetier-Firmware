"""Small independent checks for solo_auto_paths, no firmware archive required."""
from contextlib import redirect_stdout
from io import StringIO
from random import Random
import unittest
from unittest.mock import patch

import solo_auto_paths as auto


def enumerate_paths(entries, arcs, blocked, width):
    """Advance forward, recording an instant before every open instruction."""
    todo = [(i, 0, ()) for i in entries]
    while todo:
        i, now, row = todo.pop()
        if i is None:
            yield (row + (now,)*(width+1-len(row)))[1:]
            continue
        if not blocked[i]:
            row += (now,)
            if len(row) == width+1:
                yield row[1:]
                continue
        todo.extend((j, now+cost, row) for j, cost in arcs[i])


def dominates(a, b):
    return all(x >= y for x, y in zip(a, b, strict=True))


class TestProfiles(unittest.TestCase):
    def test_graphs(self):
        # Masked chunks are acyclic. Open loops, early exits and multiple
        # entry contexts are allowed. Distinct outgoing edges can cost differently.
        rng = Random(2995)
        for _ in range(200):
            n, width = rng.randrange(2, 8), rng.randrange(1, 5)
            blocked = [rng.randrange(2) for _ in range(n)]
            arcs = []
            for i in range(n):
                available = [j for j in range(n) if not (blocked[i] and blocked[j]) or i < j]
                targets = rng.sample(available, rng.randrange(min(2, len(available))+1))
                arcs.append([(j, rng.randrange(1, 11)) for j in targets or [None]])
            entries = range(n)
            raw = set(enumerate_paths(entries, arcs, blocked, width))
            expected = {r for r in raw if not any(dominates(t, r) for t in raw if t != r)}
            def solve(cap):
                return auto.separate({0: entries}, blocked, arcs.__getitem__, width, cap)[0]
            self.assertEqual(set(solve(len(raw)+64)), expected)
            self.assertEqual(solve(1), (auto.envelope(raw),))
            limited = solve(2)
            self.assertTrue(all(any(dominates(t, r) for t in limited) for r in raw))

    def test_branch_and_cap(self):
        # The publication branch in solo_tx_dms_publish. A faster F3
        # and a slower F4 belong to the same alternative here.
        a = (1, 3, 4, 381, 382, 386, 388)
        b = (2, 3, 300, 301, 316, 321, 336)
        split = {1: (a, b)}
        cap = auto.envelope((a, b))
        self.assertEqual(auto.profiles_for(split, 1, cap), (a, b))
        self.assertEqual(auto.profiles_for(split, 1, b), (b,))
        self.assertEqual(auto.profiles_for(split, 2, cap), (cap,))

    def test_union_before_intersection(self):
        # Either branch can demand more work. Never resurrect an old bit.
        key, other = (0xec26, 1), (0xec26, 2)
        pairs = {key: 0b111, other: 0b10}
        with patch.object(auto.chain, 'check', side_effect=[{key: 0b1001}, {key: 0b10}]), \
                redirect_stdout(StringIO()):
            result = auto.analyze({1: ((1, 5), (2, 4))}, 'test', 84, 1, pairs, {1: (2, 5)},
                                  {}, (), (), {}, (), {}, {}, 13, ())
        self.assertEqual(result, {key: 0b11, other: 0b10})


if __name__ == '__main__':
    unittest.main()
