"""Independent integer checks for a split wait, including clamp and edge cases."""
from itertools import product
from unittest import TestCase

from joint import wait_debt as w


class SplitWait(TestCase):
    def test_deadline(self):
        for level,k in enumerate(w.c.LEVELS):
            for r in range(1,3001):
                for q in (r-1,r,r+1):
                    age = k-r
                    first = w.c.deadline.first(w.c.deadline.retry(age,q,level))
                    top = max(first,1050)
                    if top<3000:
                        self.assertGreaterEqual(age+top+1,k+1)
                        self.assertLess(age+top+1,102034)
                        self.assertLessEqual(3000-top,1950)
                    else:
                        self.assertTrue(q>=2999 or r==3000)

    def test_post_edge(self):
        proof = w.bounds()
        largest = 0
        for remain,phase in product(range(1,1951),(530,534,553,3000,6000)):
            self.assertLess(remain,w.c.deadline.retry(-phase,phase+447,0))
            for gap in (0,231,423,3*423):
                for skew in (-8,0,8):
                    timer = phase+447+gap+skew
                    top = max(remain-1,timer+128)
                    paid,left = w.c.split(remain-1,top,False,False)
                    largest = max(largest,paid-phase)
                    self.assertEqual(left,0)
        self.assertEqual(largest,proof['credit16Max'])

    def test_flag_threshold(self):
        r = w.bounds()
        self.assertEqual(r['credit17Max'],4854)
        self.assertEqual(r['requiredProbe'],1148)
        for k in w.c.LEVELS:
            self.assertLess(r['credit17Max']+r['latestProbe'],k)
        self.assertEqual(r['credit17Max']+r['requiredProbe'],6002)
        self.assertEqual(r['margin'],387)

    def test_nominal_boundaries(self):
        self.assertEqual(w.c.split(3000,2999,False,False),(3000,1))
        self.assertEqual(w.c.split(3000,3000,False,False),(3001,0))
        self.assertEqual(w.c.split(3000,3001,False,False),(3002,0))
        # An ambiguous old compare would keep the entire nominal
        # delay. This case is explicitly outside the calculation.
        self.assertEqual(w.c.split(3000,2999,True,True),(0,3001))
