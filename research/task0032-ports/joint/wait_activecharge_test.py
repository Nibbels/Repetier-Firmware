from itertools import product
import unittest

import networkx as nx

from joint import wait_activecharge as a


class Charge(unittest.TestCase):
    def test_calendar(self):
        for costs,n in product(a.COSTS,(98,700,1800)):
            seq = a.exclude(n,costs)
            self.assertTrue(all(x[0]>y[0] for x,y in zip(seq,seq[1:])))
            self.assertLess(seq[-1][1],n)
            for i,(t,h,q) in enumerate(seq):
                # Independent event calendar and enumeration of possible T1 counts.
                counts = [b+len(range(p,t+1,p)) for p,b in zip(a.PERIODS,a.CARRY)]
                self.assertEqual((h,q),(sum(counts),sum(c*k for c,k in zip(costs,counts))))
                if h>=n:
                    m = max(min(h,h-n+k) for k in range(n+1) if 4*k<=h-n+k)
                    self.assertLessEqual(5*n+q+a.RATE*m,seq[i+1][0])

    def test_fail_closed(self):
        for n,c,r in ((1,a.COSTS[1],226),(98,a.COSTS[1],230),(98,a.COSTS[0],500),
                      (0,a.COSTS[0],226),(98,(1,2),226)):
            with self.assertRaises(ValueError):
                a.exclude(n,c,r)

    def test_cycle(self):
        h = nx.DiGraph([(0,1),(1,2),(2,1),(2,3)])
        for k in (-6,-5,-4):
            edges = {0:[(1,2)],1:[(2,5)],2:[(1,k),(3,1)],3:[]}
            if k<=-5:
                self.assertEqual(a.potential(h,0,3,edges,8),(16,16))
            else:
                with self.assertRaises(ValueError):
                    a.potential(h,0,3,edges,8)

    def test_rearm(self):
        path = [(i,) for i in (0,1,2,3,4,5,a.ARM,7)]
        h = nx.path_graph(path,create_using=nx.DiGraph)
        def run(mask,cost):
            return a.proof(h,path[0],path[-1],set(mask),lambda u,v:cost,a.RATE)
        mask = [path[0],*path[-2:]]
        self.assertEqual(run(mask,89)['excess'],13+7*89+262-4*a.RATE)
        with self.assertRaises(ValueError):
            run(mask,90)
        with self.assertRaises(ValueError):
            run(mask+[path[1]],1)
