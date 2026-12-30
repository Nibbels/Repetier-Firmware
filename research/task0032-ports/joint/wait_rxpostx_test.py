from math import isqrt
from unittest import TestCase

import networkx as nx

from joint import wait_rxpostx as x


class PostX(TestCase):
    def test_grid(self):
        motion=x.trajectory()
        self.assertEqual(motion['entry'],[3933,4217,4581,4581])
        self.assertEqual(motion['period'],[4039,3771,3493,3475])
        self.assertEqual(motion['firstReuse'],[1562,None,1617,1657])
        self.assertEqual(x.energy(1616),4581**2)
        self.assertEqual(x.energy(1613),4703**2)
        self.assertEqual(x.energy(1614),4581**2+2*x.D)
        self.assertEqual(x.energy(1615),4581**2+x.D)
        self.assertEqual(x.energy(1677),5048**2)

    def test_rounding(self):
        for k in range(1555,1677):
            denom=isqrt(x.energy(k))+isqrt(x.energy(k+1))
            self.assertLess((x.period(k)-1)*denom,32000000)
            self.assertGreaterEqual(x.period(k)*denom,32000000)
        for k in (1554,1677,1585.0,True):
            self.assertRaises(ValueError,x.period,k)

    def test_paths(self):
        self.assertEqual(x.name(1555,1),'riseOld')
        self.assertEqual(x.name(1557,1),'mixed')
        self.assertEqual(x.name(1585,1),'joinCap')
        self.assertEqual(x.name(1590,2),'capLeadNew')
        self.assertEqual(x.name(1617,2),'reuseNew')
        self.assertEqual(x.name(1653,1),'fastLeadOld')
        self.assertEqual(x.name(1654,255,True),'fastHeld')
        self.assertRaises(ValueError,x.name,1653,1,True)
        self.assertRaises(ValueError,x.name,1654,256)

    def test_missing_graph(self):
        g=nx.DiGraph()
        nx.add_path(g,[x.w.START,x.w.END])
        self.assertRaises(ValueError,x.restrict,g,'unknown',{})
        for name in ('join','cap','mixed'):
            self.assertRaises(AssertionError,x.restrict,g,name,{})
