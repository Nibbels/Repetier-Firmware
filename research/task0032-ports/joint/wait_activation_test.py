"""Small checks of the activation oracle and the paired drain domain."""
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activation as w


class Activation(TestCase):
    def test_primary_period(self):
        for a,p,r in ((228570,47338,66946),(914280,23669,33473),
                      (1580641,18008,25458),(1580642,17998,25458)):
            for q,gain,extra in product((-3,0,1),(0,152),(0,1)):
                period,end,rate,h,balance = w.expected(30,a,q,gain,extra)
                self.assertEqual((period,end),(p,a+a))
                self.assertLessEqual(rate**2,end)
                self.assertGreater((rate+1)**2,end)
                self.assertEqual(h,rate*gain>>16)
                self.assertEqual(balance-h,q+1+extra)
                self.assertEqual(w.expected(1,a,q,gain,extra),(r,0,0,0,q+1+extra))

    def test_into_new_retirement(self):
        # q=+1 held against DIR=-1. A forward base call, unlike publishing
        # its plan, suffices to admit a direction change without a drain.
        self.assertFalse(w.interval.ss.eligible(1,-1))
        for carry in (0,1):
            p = w.expected(1,228570,1,152,carry)[-1]
            self.assertEqual(p,2+carry)
            self.assertTrue(w.interval.ss.eligible(p,-1))

    def test_drain_invariance(self):
        # Compare the entire signed admission range, projecting only the
        # next pulse or DIR. Only a singleton can depend on draining.
        differences = set()
        for p,d in product(range(-32767,16385),(-1,0,1)):
            if w.interval.ss.eligible(p,d)!=w.interval.ss.eligible(p,d,True):
                differences.add((p,d))
            if abs(p)>=2 and p*d>0:
                self.assertTrue(w.interval.ss.eligible(p-d,d))
        self.assertEqual(differences,{(-1,0),(-1,1),(1,0),(1,-1)})

    def test_mismatch(self):
        match = ({'activations':288},[w.MOVE,0x2cc84,0x312a8,w.interval.DRAIN,0xd8cc])
        with patch.object(w.owners,'check',return_value={'source':'model'}):
            for bad in ([],[({},match[1])],[(match[0],match[1][:-1])]):
                with patch.object(w.pair,'collect',return_value=[match]*3+bad):
                    self.assertRaises(AssertionError,w.check,None)
