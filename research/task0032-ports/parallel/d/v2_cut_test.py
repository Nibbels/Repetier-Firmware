import unittest
from unittest.mock import patch

from parallel.d import v2_cut as v


class TestWire(unittest.TestCase):
    def test_sender(self):
        self.assertEqual(v.wire(275*v.MS), (148044506,148045146,148058586))
        self.assertEqual(v.cut()['beforeTest'],108140)
        self.assertEqual(v.cut()['readBeforeTestAtLeast'],107242)
        self.assertEqual(v.cut()['readBeforeTestAtMost'],108107)
        self.assertEqual(v.cut()['beyondOneFull'],12)
        with patch.object(v,'MAX_READ',910):
            self.assertEqual(v.cut()['beyondOneFull'],0)
        self.assertEqual(v.cut()['noBit500'],3130165)

    def test_ties_excluded(self):
        r=v.cut()
        for i,k,m in [(0,'firstBitAfter','noBitWholeMs'),(1,'firstEndAfter','noEndWholeMs')]:
            self.assertEqual(v.wire(r[k]-1)[i],v.REMOVED)
            self.assertEqual(v.wire(r[k])[i],v.REMOVED+1)
            self.assertEqual(r[m],305)
            self.assertLess(v.wire(304*v.MS)[i],v.REMOVED)
            self.assertGreater(v.wire(305*v.MS)[i],v.REMOVED)

    def test_overlap(self):
        with patch.object(v,'MAX_READ',108140), self.assertRaises(ValueError):
            v.cut()
        with patch.object(v,'ORIGIN',v.ORIGIN-1), self.assertRaises(ValueError):
            v.cut()
        for t in (True,275.0,-1):
            with self.assertRaises(ValueError):
                v.wire(t)
