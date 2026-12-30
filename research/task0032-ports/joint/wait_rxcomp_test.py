from unittest import TestCase

import networkx as nx

from joint import wait_rxcomp as c


class Compensation(TestCase):
    def test_calendar(self):
        self.assertEqual(c.phase(26937),112)
        self.assertEqual(c.phase(125),248)
        for n in (False,0,26937.0,26936,26938,62,1312,7937):
            self.assertRaises(ValueError,c.phase,n)

    def test_rejoin(self):
        root,short,tick,pulse,join,end = [(p,) for p in (0xdef8,0xdefa,0xdefc,0xdf1a,0xdf1e,0xe23a)]
        g = nx.DiGraph()
        g.add_weighted_edges_from([(root,short,1),(short,join,2),(root,tick,2),
                                   (tick,pulse,15),(pulse,join,54),(join,end,270)])
        def finish(u):
            self.assertEqual(u,end)
            return 5
        def run(*blocked):
            return c.longest(g,root,lambda u,z:g[u][z]['weight'],finish,set(blocked))
        self.assertEqual(run(0xdefc),286)
        self.assertEqual(run(0xdefa),354)
        self.assertEqual(run(),354)
        g[tick][pulse]['weight'] += 1
        self.assertEqual(run(),355)
        self.assertEqual(run(0xdf1a),286)
        self.assertRaises(ValueError,run,0xdf1e)
