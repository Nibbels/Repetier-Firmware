from itertools import product
import unittest

import networkx as nx

from joint import wait_rxwarm as w


class Warmup(unittest.TestCase):
    def test_origin(self):
        self.assertEqual(w.closure(13),{(0,0)}|{(13,i) for i in range(14)})
        self.assertEqual(len(w.closure(320)),322)
        for t in (True,0,-1,321,1.0):
            self.assertRaises(ValueError,w.closure,t)

    def test_sei(self):
        instructions = [('sei',''),('sei',''),('nop',''),('nop',''),('cli',''),
                        ('nop',''),('sei',''),('nop',''),('out','0x3f, r0'),('nop',''),('reti','')]
        path = [(i,()) for i in range(len(instructions))]
        g = nx.path_graph(path,create_using=nx.DiGraph)
        self.assertEqual(w.guaranteed(g,path,instructions.__getitem__),{path[i] for i in (3,4,8)})
        # A second path bypassing SEI must revoke the merged opening.
        g.add_edge(path[5],path[7])
        self.assertEqual(w.guaranteed(g,path,instructions.__getitem__),{path[3],path[4]})

    def test_every_cut(self):
        # Enumerate independently, retaining the instruction at the cut,
        # even if a nested RETI just returned to an open boundary.
        g = nx.DiGraph([(0,1),(0,2),(1,3),(2,3),(2,4),(3,4),(3,5),(4,5),(5,6)])
        def cost(u,v):
            return 1+(2*u+v)%5
        for bits in product((False,True),repeat=5):
            opens = {k for k,on in enumerate(bits,1) if on}
            for n in (1,2,4,7):
                prices = w.backward(g,list(nx.topological_sort(g)),opens,cost,n)
                self.assertEqual(prices[6],{-1:5})
                for start in range(6):
                    row = {}
                    for path in nx.all_simple_paths(g,start,6):
                        t,k = 0,0
                        for u,v in zip(path,path[1:]):
                            t += cost(u,v)
                            if v in opens:
                                k += 1
                                if k<=n:
                                    row[k] = max(row.get(k,0),t)
                        if k<n:
                            row[-1-k] = max(row.get(-1-k,0),t+5)
                    self.assertEqual(row,prices[start])

    def test_long_closed_suffix(self):
        g = nx.path_graph(9,create_using=nx.DiGraph)
        rows = w.backward(g,list(range(9)),{1,2,3},lambda u,v:2,3)
        self.assertEqual(rows[0],{1:2,2:4,3:6})
        self.assertEqual(rows[1],{1:2,2:4,-3:19})
        self.assertEqual(rows[3],{-1:15})
        for n in (False,0,-1,0.5):
            self.assertRaises(ValueError,w.backward,g,[],set(),None,n)
        self.assertRaises(ValueError,w.restrict,g,{},'unknown')
