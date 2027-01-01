"""Independent integer and allocation checks for the last visible RX."""
from itertools import product
import unittest

from parallel.d import tail_rx as r, wrap_early_test


class TailRxTests(unittest.TestCase):
    def setUp(self):
        fixture = wrap_early_test.EarlyTests()
        fixture.setUp()
        self.proof = fixture.proof
        self.costs = dict(samples=[101, 175, 119], body=113)
        self.awake = (231, 85, 82)

    def test_strict_bound(self):
        args = (self.proof, self.costs, 30)
        q = r.window(*args, 8192, 0, 992, 632, self.awake)
        self.assertEqual((q['free'], q['selection'], q['reti']), (4, 8189, 8271))
        self.assertEqual([u['end'] for u in q['active']], [5550, 7732])
        self.assertEqual([(u['m'], u['regular'], u['switch']) for u in q['rows']],
                         [(0,6406,6713), (1,8189,8188)])
        self.assertEqual(q['rows'][1]['old'], 5)
        for h, price, charges in ((8189, 992, self.awake), (8192, 995, self.awake),
                                  (8192, 992, (232, 85, 82)), (8192, 992, r.RESERVE)):
            with self.assertRaisesRegex(ValueError, 'selection horizon'):
                r.window(*args, h, 0, price, 632, charges)
        with self.assertRaisesRegex(ValueError, 'selection horizon'):
            r.window(self.proof, self.costs, 28, 8192, 0, 992, 632, self.awake)
        with self.assertRaisesRegex(ValueError, 'rivals'):
            r.window(*args, 12289, 1, 992, 632)

    def test_alternate_classes(self):
        for ticks, p, ordinary, h, bounds in (
                (16,992,632,14831,[14193]),
                (24,992,632,12288,[11526,12043]),
                (30,1402,690,12288,[11812,12209]),
                (36,1402,690,12288,[11571,11967])):
            for older, expected in enumerate(bounds):
                q = r.window(self.proof, self.costs, ticks, h, older, p, ordinary)
                self.assertEqual(q['reti'], expected)
                self.assertLess(q['selection'], h)
                releases = [0]
                while releases[-1] < h:
                    releases.append(releases[-1]+(q['first'] if len(releases)==1 else q['later']))
                self.assertEqual(q['free'], len(releases)-1)
                for row in q['rows']:
                    pre, last = self.proof[-2:]
                    joint = max(last[k] + sum(pre[z] for z in new)
                                for k in range(row['old']+1)
                                for new in product(range(3,row['kT']+1), repeat=row['m'])
                                if k+sum(new)<=row['kT'])
                    self.assertEqual(joint, row['parts'])

    def test_reentry_reservation(self):
        raw, _, _, fragment, _, _ = self.proof
        rivals = [992,632,85]
        self.assertEqual(r.returns(raw, []), 2)
        self.assertEqual(r.returns(raw, rivals), 3)
        self.assertEqual(r.old_budget(fragment, rivals, 1, 4, 231, 2086, 2160), 5)
        with self.assertRaisesRegex(ValueError, 'missing rivals'):
            r.old_budget(fragment, rivals, 2, 4, 231, 2086, 2160)
        # Equality cannot rule out another autonomous A.
        need = 6+111+992+2*231+fragment[6]
        self.assertGreater(r.old_budget(fragment, rivals, 1, 4, 231, 2086, need-2086), 5)
        self.assertEqual(r.old_budget(fragment, rivals, 1, 4, 231, 2086, need-2085), 5)

    def test_raster_phases(self):
        for h in (8192,12288,14831):
            for phase in range(4096):
                self.assertLessEqual(len(range(phase, h, 4096)), (h+4095)//4096)
            self.assertLess(h, 16384-64)
