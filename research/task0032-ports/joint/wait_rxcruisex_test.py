from math import isqrt
from unittest import TestCase

import networkx as nx

from joint import wait_rxcruisex as c


class CruiseX(TestCase):
    def test_constant_distance(self):
        self.assertEqual(c.trajectory(),dict(first=488,reuse=490,through=912,
                                             booking=702,period=1072,phase=558))
        for k in range(488,913):
            root = isqrt(min(14939**2,457140*k))
            total = root+14939
            ticks = c.period(k)
            self.assertLess((ticks-1)*total,32000000)
            self.assertGreaterEqual(ticks*total,32000000)
        for k in (487,913,True,488.0):
            self.assertRaises(ValueError,c.period,k)

    def test_brake(self):
        for r,k in ((0,913),(298,913),(299,914),(300,914),(987,915),(14938,1401),(14939,None)):
            expect = next((i for i in range(913,1402)
                           if r*r+457140*(1401-i)<14939**2),None)
            self.assertEqual(k,expect)
            self.assertEqual(c.first_drop(r),k)
        self.assertEqual(299**2+488*457140,14939**2)
        for r in (-1,14940,False,987.0):
            self.assertRaises(ValueError,c.first_drop,r)
            self.assertRaises(ValueError,c.tail_period,915,r)

    def test_rounding(self):
        for k in (913,914):
            self.assertEqual(c.tail_period(k,0),1072)
        for r in (0,613,614,987):
            self.assertEqual(c.tail_period(915,r),1073 if r<614 else 1072)
        self.assertEqual(c.tail_period(1401,14939),1072)
        self.assertEqual(c.tail_period(1401,0),31999999//676+1)
        for k in (912,1402,False,913.0):
            self.assertRaises(ValueError,c.tail_period,k,0)

    def test_incomplete(self):
        g = nx.DiGraph()
        nx.add_path(g,[c.w.START,c.w.END])
        self.assertRaises(ValueError,c.restrict,g,'unknown',True)
        for kind in c.KINDS:
            self.assertRaises((ValueError,AssertionError),c.restrict,g,kind,False)
        slot = bytearray(c.s.SLOT)
        slot[52] ^= 1
        self.assertRaises(ValueError,c.trajectory,slot)
