from math import isqrt
from unittest import TestCase

import networkx as nx

from joint import wait_rxrasterx as r, wait_rxrasterz as z


class RasterX(TestCase):
    def test_fixed_grid(self):
        plan=r.trajectory()
        self.assertEqual(plan['entry'],[3037,3402,3503,3825])
        self.assertEqual(plan['period'],[5205,4658,4527,4151])
        self.assertEqual(plan['firstReuse'],[1440,1466,1501,1527])
        for i,k in enumerate(r.JOIN,1):
            p=z.plan(i+16)
            self.assertEqual(p['first'],k+1)
            self.assertEqual((p['dx'],p['de'],p['advance']),r.amount(i))
            self.assertTrue(p['stable'])
            self.assertEqual(p['exitEnergy'],r.RATE[i]**2)
            self.assertEqual(r.energy(k),z.plan(i+15)['exitEnergy'])

    def test_rounding(self):
        for k in range(1433,1555):
            i=r.segment(k)
            denom=isqrt(r.energy(k))+isqrt(min(r.RATE[i]**2,r.energy(k)+r.D))
            self.assertLess((r.period(k)-1)*denom,32000000)
            self.assertGreaterEqual(r.period(k)*denom,32000000)
        for k in (1432,1555,1433.0,True):
            self.assertRaises(ValueError,r.period,k)

    def test_cases(self):
        self.assertEqual(r.name(1434,0),'baseOld')
        self.assertEqual(r.name(1464,2),'baseNew')
        self.assertEqual(r.name(1441,1),'reuseOld')
        self.assertEqual(r.name(1515,255),'reuseNew')
        self.assertEqual(r.name(1440,9),'reuse')
        for k in r.JOIN:
            self.assertRaises(ValueError,r.name,k,0)
        self.assertRaises(ValueError,r.name,1434,256)

    def test_changed_slot(self):
        for i in range(len(r.SLOTS)):
            changed=list(r.SLOTS)
            changed[i]=changed[i][:40]+bytes(4)+changed[i][44:]
            self.assertRaises(ValueError,r.trajectory,changed)

    def test_missing_graph(self):
        g=nx.DiGraph()
        nx.add_path(g,[r.w.START,r.w.END])
        self.assertRaises(ValueError,r.restrict,g,'unknown',{})
        for kind in ('held','reuse'):
            self.assertRaises(AssertionError,r.restrict,g,kind,{})
