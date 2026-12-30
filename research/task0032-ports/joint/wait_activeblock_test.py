"""Boundary controls for the two X44 blocking waits and service budgets."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activeblock as w


class ActiveBlock(TestCase):
    def test_ring(self):
        for head in range(64):
            for tail in range(64):
                free = (tail-head-1)&63
                self.assertEqual(free==0,(head+1)&63==tail)
                self.assertEqual(free==63,head==tail)
                for retired in range(64-free):
                    self.assertEqual(((tail+retired)%64-head-1)&63,free+retired)
        # With one byte too many, an empty ring would still wait.
        self.assertLess((0-0-1)&63,64)

    def test_demands(self):
        for prices in (w.MIXED,w.WIDE):
            a,b,o = prices
            for period in (640,2470,3001,4096,16384):
                for i in range(1,21):
                    for t in (period*i-1,period*i):
                        counts = [2+t//3001,2+t//2470,2+t//4096,2+t//16384,4+t//640]
                        total = 146+sum(c*n for c,n in zip((1570,a,b,o,82),counts))
                        self.assertEqual(w.demand(t,prices),(total,sum(counts),counts[0]))
                        self.assertEqual(w.demand(t,prices,1)[0],total-(counts[0]-1)*1277)
        self.assertRaises(ValueError,w.demand,0,(231,691,85))
        self.assertRaises(ValueError,w.prefix,10,long=-1)
        self.assertRaises(ValueError,w.prefix,True)

    def test_backlog(self):
        for prices,tail,calls in ((w.MIXED,77378,210),(w.WIDE,257770,680)):
            row = w.backlog(prices)
            self.assertEqual((row['tailBy'],row['otherCalls']),(tail,calls))
            t = row['selectionBy']+1
            cost,n,_ = w.demand(t,prices)
            self.assertLess(640+5*(n+1)+cost,t)
            self.assertGreaterEqual(640+6*(n+1)+cost,t)
            self.assertEqual(t+45,tail)

    def test_openings(self):
        for count,minimum,tail in ((98,3,56695),(25,14,56248)):
            self.assertEqual(w.ready(count,openings=minimum),
                             dict(possible=count-1,tailBy=tail))
            self.assertIsNone(w.ready(count-1,openings=minimum)['tailBy'])
        self.assertIsNone(w.ready(25)['tailBy'])
        # Timer paths with no openings cannot be given the long price.
        with patch.object(w,'SHORT',1570):
            self.assertIsNone(w.ready(98)['tailBy'])
        for args in ((0,),(101,),(1,0),(1,6),(1,True),(1,5,4)):
            self.assertRaises(ValueError,w.ready,*args)
