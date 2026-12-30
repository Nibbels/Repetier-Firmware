from math import isqrt
from unittest import TestCase

import networkx as nx

from joint import wait_rxbrakelate as l


class BrakeLate(TestCase):
    def test_horizon(self):
        self.assertEqual(l.trajectory(),dict(first=1052,through=1401,minPeriod=1072,
                                             maxPeriod=47338,phase=4))
        for n in (1051,1402,1052.0,True):
            self.assertRaises(ValueError,l.period,n)
        self.assertEqual(l.period(1052),(1072,1266))
        self.assertEqual(l.period(1400),(1072,19608))
        self.assertEqual(l.period(1401),(1072,47338))

    def test_exit_energy(self):
        for k in range(1052,1402):
            lo,hi = l.period(k)
            for r in l.RATES:
                a = isqrt(min(14939**2,r*r+457140*(1402-k)))
                b = isqrt(min(14939**2,r*r+457140*(1401-k)))
                ticks = l.c.tail_period(k,r)
                self.assertGreaterEqual(a+b,676)
                self.assertLess((ticks-1)*(a+b),32000000)
                self.assertGreaterEqual(ticks*(a+b),32000000)
                self.assertTrue(lo<=ticks<=hi)
        self.assertEqual(l.c.first_drop(7976),1052)
        self.assertEqual(l.c.first_drop(7977),1053)

    def test_fast_boundary(self):
        for k,r in ((1364,0),(1401,4096)):
            energy = r*r+(1401-k)*l.D
            self.assertGreaterEqual(energy,2**24)
            self.assertGreaterEqual(isqrt(energy)+isqrt(energy+l.D),8192)
        self.assertLess(36*l.D,2**24)
        self.assertLess(4095**2,2**24)
        self.assertEqual(l.c.tail_period(1365,4095),2767)

    def test_987(self):
        self.assertEqual(l.c.tail_period(1052,987),1263)
        self.assertEqual(l.c.tail_period(1401,987),14659)
        self.assertEqual([k for k in range(1052,1403) if (-4*(k-1))%1402<4],[1052])
        for distance in range(256):
            d,jobs = l.c.e.chain(False,distance)
            self.assertEqual(d,min(distance,2))
            self.assertEqual(jobs,['pulse','off'])

    def test_missing(self):
        g = nx.DiGraph()
        nx.add_path(g,[l.w.START,l.w.END])
        self.assertRaises(ValueError,l.restrict,g,'unknown',True,{})
        for kind in l.KINDS:
            self.assertRaises(AssertionError,l.restrict,g,kind,False,{})
