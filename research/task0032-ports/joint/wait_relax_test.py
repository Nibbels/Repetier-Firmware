"""Regression cases for stationary lead release. No archived build needed."""
from collections import Counter
from itertools import product
from unittest import TestCase

from joint import wait_relax as r


class Release(TestCase):
    def test_illegal_retirements(self):
        edges = list(r.writers.edges())
        self.assertEqual(r.invariant(edges),121)
        for tag in ('retry','seamless','productive-or-repeat'):
            self.assertRaises(AssertionError,r.invariant,edges+[((1,1),(0,0),tag)])
        # Substituting a lead-preserving transition at each stationary exit
        # must independently break the invariant, even with a successor.
        for n in range(1,41):
            self.assertRaises(AssertionError,r.invariant,edges+[((n,1),(n-1,0),'retry')])

    def test_nominal_sign(self):
        for h,q,d in product((1,2,16383),(-32767,-2,-1,0,1,2,16384),(-1,1)):
            pending = q+h
            self.assertTrue(-32768<=pending<=32767)
            after = pending-h
            can_start = after*d>0 or abs(after)>=2
            result = r.decision(-8,h,q,d,False,0)
            self.assertEqual(result=='arm',can_start)
            self.assertEqual(result=='held',after*d==-1)
            self.assertEqual(result=='settled',not after)
            self.assertEqual(r.decision(-8,h,q,d,True,0),'running')
        for bad in ((-1,0,1),(16384,0,1),(0,-32768,-1),(0,16385,1),(1,0,0)):
            self.assertRaises(ValueError,r.decision,1,*bad,False,0)

    def test_relax_tick(self):
        for sign,ticks in product((-1,1),(1,2,70)):
            decision = lambda n,t:r.decision(sign*n,2,-2,1,False,t)
            self.assertEqual(decision(321,ticks),'bypass')
            for n in (1,320):
                self.assertEqual(decision(n,ticks),'countdown')
                self.assertEqual(decision(n,ticks-1),'arm' if ticks==1 else 'countdown')
                self.assertEqual(r.decision(sign*n,0,-2,1,False,0),'zero')

    def test_grid(self):
        cases = list(r.cases())
        self.assertEqual(len(set(cases)),len(cases))
        counts = Counter(r.decision(*args[:6]) for args in cases)
        self.assertEqual(counts,dict(bypass=4,countdown=962,zero=240,running=360,
                                     held=72,settled=72,arm=218))
        self.assertEqual({args[-2:] for args in cases if r.decision(*args[:6])=='arm'},
                         set(product((0,1,2,255),(0,36,255))))

    def test_zero_pending(self):
        # A zero initial balance can hide any positive lead. At the point
        # of release exactly one reversal magnitude still suppresses arming.
        for h in range(1,16384):
            self.assertEqual(r.decision(8,h,-h,-1,False,0),'arm')
            self.assertEqual(r.decision(8,h,-h,1,False,0),'held' if h==1 else 'arm')
