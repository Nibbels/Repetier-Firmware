from math import isqrt
from unittest import TestCase

import networkx as nx

from joint import wait_rxbrakex as b


class BrakeX(TestCase):
    def test_horizon(self):
        self.assertEqual(b.trajectory(),dict(first=913,through=1051,minPeriod=1072,
                                             maxPeriod=1265,exitRates=14940))
        for k in (912,1052,True,913.0):
            self.assertRaises(ValueError,b.period,k)

    def test_exits(self):
        for k in range(913,1052):
            lo,hi = b.period(k)
            for r in b.RATES:
                speed = lambda n: min(isqrt(n*457140+r*r),14939)
                den = speed(1402-k)+speed(1401-k)
                ticks = b.c.tail_period(k,r)
                self.assertLess((ticks-1)*den,32000000)
                self.assertGreaterEqual(ticks*den,32000000)
                self.assertTrue(lo<=ticks<=hi)
        self.assertEqual(b.c.first_drop(7948),1051)
        self.assertEqual(b.c.first_drop(7949),1052)

    def test_987(self):
        self.assertEqual(b.c.first_drop(987),915)
        self.assertEqual(987**2+(1401-986)*457140,190687269)
        self.assertEqual(isqrt(190687269),13808)
        self.assertEqual(1432-986,446)
        self.assertEqual((-4*986)%1402,262)

    def test_missing(self):
        g = nx.DiGraph()
        nx.add_path(g,[b.w.START,b.w.END])
        self.assertRaises(ValueError,b.gates,1)
        self.assertRaises(AssertionError,b.restrict,g,True,{})
        self.assertRaises(AssertionError,b.writers,{'Motion.h':''})
