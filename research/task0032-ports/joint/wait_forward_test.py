"""Small independent checks for wait_forward, no build artifacts."""
from itertools import product
from unittest import TestCase

from joint import wait_forward as w


class Stationary(TestCase):
    def test_strict(self):
        for lag in (26251,26315,26379,26443,26507):
            threshold = lag+19585
            self.assertEqual(w.margin(47338,19551,lag,19585),47338-threshold)
            for delta in (-1,0,1):
                self.assertEqual(w.margin(threshold+delta,19551,lag,19585),delta)
                self.assertEqual(w.margin(threshold+delta,lag,19551,19585),delta)
        for invalid in (False,0,-1,1.3):
            self.assertRaises(ValueError,w.margin,47338,19551,invalid,19585)

    def test_no_positive_recrossing(self):
        # If q<=0, P=q+h. A pulse points toward -h, not through zero.
        for h in range(16384):
            for q in (-16388,-h-1,-h,min(0,1-h),0):
                p = q+h
                new = q-(p>0)+(p<0)
                self.assertLessEqual(new,0)
                self.assertEqual(abs(new+h),max(0,abs(p)-1))

    def test_singleton(self):
        # At q=1 the fixed lead and DIR distinguish just two classes.
        held = []
        for h,d in product(range(16384),(-1,0,1)):
            if not w.interval.ss.eligible(1+h,d):
                held.append((h,d))
            self.assertTrue(w.interval.ss.eligible(1+h,d,True))
        self.assertEqual(held,[(0,-1),(0,0)])
        # A new booking or a new lead ends the exclusion.
        for _,d in held:
            self.assertTrue(w.interval.ss.eligible(2,d))

    def test_density(self):
        for n in range(7,128):
            for e in range(1,n//7+1):
                last = (e-1)*n//e
                self.assertEqual(last,n-(n+e-1)//e)
                self.assertLessEqual(last,n-7)
        self.assertEqual((7-1)*7//7,6)  # a dense line may still book on the last X
