from unittest import TestCase

import networkx as nx

from joint import wait_activeamort as a


class FrozenQueue(TestCase):
    def test_domain_and_subsets(self):
        for args in ((True,),(-1,),(1,False),(8,7),(8,8,0),(8,8,30.0),
                     (8,8,30,False),(8,8,30,41)):
            self.assertRaises(ValueError,a.bound,*args)
        self.assertEqual(a.bound(0),0)
        self.assertEqual(a.bound(1),11180)
        self.assertEqual(a.bound(393),2186687)
        self.assertEqual(a.bound(357,393),1995095)
        self.assertEqual(a.bound(357,429),2001835)
        self.assertGreater(a.bound(357,429),a.bound(357))
        self.assertGreater(a.bound(393,minimum=1),2377308)
        self.assertEqual(a.FULL,12935+3*231)

    def test_counterexamples(self):
        maxima = {0:4860,1:10718,2:4961,4:6157,8:5641,12:6938,15:10718}
        a.verify_costs(maxima)
        for mask,cost in maxima.items():
            self.assertRaises(ValueError,a.verify_costs,{mask:cost+1})
        self.assertRaises(ValueError,a.verify_costs,{16:1})
        # Same ARM in two distinct calls is charged twice. In a cycle
        # with no repetition witness it cannot be counted just once.
        u,v,w = (a.ARM,1),(0,1),(a.ARM,2)
        g = nx.DiGraph([(u,v),(v,w)])
        self.assertEqual(a.phase.count(g,{a.ARM}),2)
        g.add_edge(w,v)
        self.assertRaises(ValueError,a.phase.count,g,{a.ARM})

    def test_extreme_segments(self):
        # A partial first segment may finish in the first Timer1.
        # Admit a separate call for every activation, finish and division,
        # and let an adversarial subset pick the most expensive calls.
        for total in (1,29,30,31,357,393,429):
            for slots in (1,7,40):
                for left in range(31):
                    ends = list(range(left,total+1,30))[:2*slots]
                    starts = [0]+ends if left==30 else ends
                    starts = starts[:2*slots]
                    prices = sorted([11180]*len(starts)+[5423]*len(ends)+
                                    [6103]*(1+len(starts))+[5322]*total,reverse=True)
                    for n in {0,1,total//2,total}:
                        self.assertLessEqual(sum(prices[:n]),a.bound(n,total,slots=slots))
