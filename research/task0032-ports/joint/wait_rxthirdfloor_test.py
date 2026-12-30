from unittest import TestCase

import networkx as nx

from joint import wait_rxthirdfloor as p


class ThirdFloor(TestCase):
    def test_require_the_pulse(self):
        g = nx.DiGraph()
        g.add_weighted_edges_from([(0,1,1),(1,3,1),(0,2,381),(2,3,286)])
        self.assertEqual(nx.shortest_path_length(g,0,3,weight='weight'),2)
        self.assertEqual(p.shortest(g,0,3,2,'weight'),[381,286])
        self.assertRaises(ValueError,p.shortest,g,0,3,0,'weight')
        g.add_edge(3,2,weight=1)
        self.assertRaises(ValueError,p.shortest,g,0,3,2,'weight')

    def test_both_ends(self):
        span = p.window(2323713,2337153,2321960,2221647,680)
        self.assertEqual(span['through'],2339072)
        self.assertEqual(span['x702'],2367167)
        floor = span['through']-214*680
        self.assertRaises(ValueError,p.window,2323713,2337153,2323713,2221647,680)
        self.assertRaises(ValueError,p.window,2323713,2337153,2321960,floor,680)
        self.assertEqual(p.window(2323713,2337153,2321960,floor+1,680)['x702'],2339073)
