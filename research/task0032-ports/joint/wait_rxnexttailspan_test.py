from unittest import TestCase
from joint import wait_rxnexttailspan as n, wait_rxslowspan_test as old


class NextTailSpan(TestCase):
    def test_calendar(self):
        for number,(b,o,fee) in n.PAIRS.items():
            first=n.fg.grid.TIMES[number-159]
            bs,os=n.fg.grid.calendar(n.fg.cut.CUTS[number-159],first+15359)
            stamp,=(t for i,t,c in bs if i==b and c==fee)
            self.assertEqual(os,[(o,stamp-64,80)])
            self.assertIn((b-1,stamp-4096,339),bs)

    def test_larger_b(self):
        data=old.SlowSpan()
        data.setUp()
        at=n.fg.cut.CUTS[-1]
        cal=n.fg.grid.calendar(at,n.fg.grid.TIMES[-1]+15359)
        row=dict(packet=175,at=at)
        clock=data.clock|dict(booking=4898)
        f=n.prior.prior.triple
        args=(row,data.paths,cal,data.front,clock,n.x)
        proof,pair=f(*args,n.PAIRS)
        self.assertEqual(proof['first'],1244)
        self.assertEqual(pair,((30888,276),(8351,80)))
        self.assertRaises(ValueError,f,*args,{175:(30888,8351,270)})

    def test_feature(self):
        self.assertLess(n.fg.MID,n.fg.cut.CUTS[9])
        self.assertGreater(n.fg.RESUME,n.fg.grid.TIMES[9]+15359)
        self.assertLess(n.fg.RESUME,n.fg.cut.CUTS[10])
