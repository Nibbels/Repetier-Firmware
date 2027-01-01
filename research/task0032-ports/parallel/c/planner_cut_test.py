"""Independent placement of all possible V1 repeats and absolute wire bounds."""
from itertools import product
import unittest
from . import planner_cut as cut, windows as w
from .windows_test import backwards


class TestPlannerCut(unittest.TestCase):
    def setUp(self):
        self.data = w.profile()
        self.moves = w.geometry(self.data)
        self.repeats, self.before = cut.anchors(self.moves)

    def test_compressions(self):
        # Give every move an ordinal, including travel and Z. Check the
        # ranks with no warmups; inserting a warmup adds, never removes.
        seq = list(self.moves)
        for mask in product((False, True), repeat=8):
            merged = dict(zip(self.repeats, mask))
            rank, slot = {}, -1
            for i,n in enumerate(seq):
                if n in self.before:
                    old = seq[i-1]
                    self.assertLessEqual(rank[self.before[n][-1]], rank[old]-2)
                slot += not merged.get(n, False)
                rank[n] = slot

    def test_bound(self):
        args = self.data, self.moves, self.before
        for d in range(8, 64):
            rows = cut.margins(*args, d)
            ref = {n: backwards(self.data, n, edges-1, w.GAP[axis], 5, d)
                   for n, (axis, edges) in self.moves.items() if axis in w.GAP}
            for n, candidates in self.before.items():
                absolute = [(ref[a][n], a) for a in candidates if n in ref[a]]
                self.assertEqual(rows[n], max(absolute, default=None))
            self.assertEqual(all(v and v[0] > 0 for v in rows.values()), d <= 49)
        self.assertEqual(cut.check()['levels'][63]['covered'], 152)

    def test_critical_credit(self):
        # LF54 at most 42 bytes deep, with ACK55 behind it. At ledger 43
        # of Y55 remain 18 spacings. ACK54 releases N59, N60 follows N59.
        for d, nominal in ((49,468), (50,-1017)):
            margin = (61-(d-7)-1)*1485-22-3*640-38*640
            self.assertEqual(margin, nominal)
            row = cut.margins(self.data, self.moves, self.before, d)
            self.assertEqual(row[60], (margin,55))


if __name__ == '__main__':
    unittest.main()
