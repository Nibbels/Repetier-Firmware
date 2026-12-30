import unittest
from unittest.mock import patch

import networkx as nx

from joint import wait_rxhandoff as h


class Handoff(unittest.TestCase):
    def test_calendar(self):
        r = h.handoff(671,202)
        self.assertEqual((r['spare'],r['shifter']),(31,641))
        self.assertEqual(r['ages']['ticks'],[13248,51648])
        self.assertEqual(r['before']['oldWire'],235950)
        self.assertEqual([x['disabled'] for x in r['after']],[5950,7861,9772,10372,10609])

    def test_margin(self):
        for n in (-1,5,True,2.0):
            self.assertRaises(ValueError,h.after_c,n,671,202)
        self.assertEqual(h.after_c(4,681,202)['disabled'],10639)
        self.assertRaises(AssertionError,h.handoff,682,202)
        with patch.object(h,'FG',740):
            self.assertRaises(AssertionError,h.before_c,671,202)

    def test_quota(self):
        self.assertEqual(h.quota(h.FIRST),(6,3000))
        self.assertEqual(h.quota(h.HOLD),(76,36972))
        with patch.object(h,'FIRST',12288):
            self.assertRaises(AssertionError,h.after_c,4,671,202)

    def test_cut(self):
        # If readiness begins in the last open instruction its slot can be missed.
        nodes = [h.w.START]+[(i,()) for i in range(10)]+[h.w.END]
        g = nx.path_graph(nodes,create_using=nx.DiGraph)
        with patch.object(h.w,'guaranteed',return_value=set(nodes[1:-1])):
            def cost(u,v):
                return 600 if v==h.w.END else 1
            r = h.measure(g,None,cost)
            self.assertEqual((r['cut'],r['fresh']),(605,9))
            self.assertRaises(AssertionError,h.measure,g,None,lambda u,v:200)
        with patch.object(h.w,'guaranteed',return_value=set(nodes[2:-1])):
            self.assertRaises(AssertionError,h.measure,g,None,cost)
