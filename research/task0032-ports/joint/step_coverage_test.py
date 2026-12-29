"""Integration edges for the combined first-ready projection."""
from itertools import product
import unittest

from joint import step_coverage as c


class Combined(unittest.TestCase):
    def test_domain(self):
        for jobs in (-1,0,13):
            self.assertRaises(ValueError,c.compute,jobs=jobs)
        self.assertEqual(len(c.sources()),len(c.NAMES)+len(c.OTHER))
        self.assertEqual(len(c.SITES),21)
        self.assertRaises(AssertionError,c.projection,{},84,691,1523,{},{},{})

    def test_counts(self):
        bit = c.g.COMMON&-c.g.COMMON
        self.assertEqual(c.totals({1:bit,2:0,3:bit}),[2,2,1])
        self.assertEqual(c.totals({1:bit,2:c.g.COMMON}),[2,10197,10196])
        self.assertRaises(AssertionError,c.totals,{1:1})

    def test_all_directions(self):
        for tx,peer,(rx,age) in product((74,84),(False,True),c.w.AGES):
            profile = c.step_peers.profile if peer else c.w.profile
            rows = [profile(tx,old,rx,age) for old in (256,269,271)]
            mask = c.simultaneously(tx,rx,age,peer,rows)
            self.assertEqual(mask.bit_count(),max(k['open'] for k in rows))
            self.assertFalse(mask & ~c.w.gate.eligible(rx,age))
            rows[1]['open'] += 1
            self.assertRaises(AssertionError,c.simultaneously,tx,rx,age,peer,rows)
            self.assertRaises(AssertionError,c.simultaneously,tx,rx,age,peer,rows[::-1])


if __name__=='__main__':
    unittest.main()
