"""Empty queue, including restart of Timer1 in the first receive train."""
from itertools import product
from unittest import TestCase
import networkx as nx
from joint import wait_clear as c


class Clear(TestCase):
    def test_off(self):
        self.assertEqual(c.limits(516,204,0),
                         dict(first=1154,last=1371,count=3,covered=True))
        self.assertTrue(c.limits(537,204,0)['covered'])

    def test_empty(self):
        self.assertEqual(c.limits(392,170,145),
                         dict(first=1143,last=1276,count=2,covered=True))
        self.assertTrue(c.limits(392,173,145)['covered'])
        self.assertFalse(c.limits(392,174,145)['covered'])
        for grant,prefix,a in ((516,170,145),(392,204,145),(392,170,231)):
            self.assertFalse(c.limits(grant,prefix,a)['covered'])

    def test_interleavings(self):
        # If no receive gap has occurred, each new boundary selects
        # A, RX or fresh Timer1. After T1 selects, spend at most two
        # resumed cycles between each pair among three choices.
        for grant,prefix,a in ((516,204,0),(392,170,145)):
            for tx in (61,74,78,84):
                r = c.limits(grant,prefix,a,tx)
                for x,where,turn in product(range(1,tx+1),range(4),range(4)):
                    t = tx+317+grant
                    reads = []
                    for j in range(3):
                        if j==where:
                            t+=prefix
                        if a and j==turn:
                            t+=a
                        else:
                            reads.append(t+33)
                            t+=82
                            if t<x+640*len(reads):
                                break
                        t+=2
                    self.assertLessEqual(reads[0],r['first'])
                    self.assertTrue(all(v<x+640*(i+2) for i,v in enumerate(reads)))
                    self.assertLessEqual(t,r['last'])
                    self.assertLess(t,x+640*len(reads))

    def test_graph(self):
        g = nx.DiGraph()
        u,v,w,t = [(i,) for i in range(4)]
        g.add_edges_from(((u,t),(u,v),(v,w),(w,t)))
        self.assertEqual(c.path(g,u,t,{},lambda *args:2,8)[t],14)
        self.assertEqual(c.path(g,u,None,{0:3},lambda *args:2,8),{u:8,t:10})

    def test_domain(self):
        for args in ((0,1,1),(1,1,-1),(392,170,145,85)):
            self.assertRaises(ValueError,c.limits,*args)
