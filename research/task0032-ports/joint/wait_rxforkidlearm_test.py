from unittest import TestCase

from joint import wait_rxforkidlearm as p


class ForkIdleArm(TestCase):
    def setUp(self):
        self.row=dict(pc=0x36304,sp=8687,ticks=0,fifo=0,mask=517,nextA=None,neutral=True,
                      pending=0,lead=0,flags=2,flags3=12,mask3=2,mask5=0,at=31619189,
                      nextT=31652765,nextB=31621850,nextO=31621786,counter=199)
        self.args=(31631047,p.END,[34013722,34021146])
        self.front=[176,177,179,181,183,185,209]

    def test_calendar(self):
        b,o=p.quiet_span(self.row,*self.args)
        self.assertEqual((len(b),len(o)),(6,2))
        clock=p.service(self.front,b,o)
        self.assertEqual((clock['compb'],clock['overflow']),(599,680))
        proof=p.prefix.reads(self.args[0],22,(b,o),clock)
        self.assertEqual(proof['byRun'],[646,730,814])
        self.assertEqual(proof['cases'],63)

    def test_equal_edge(self):
        row=self.row|dict(nextT=p.END)
        self.assertRaises(ValueError,p.quiet_span,row,*self.args)
        p.quiet_span(row|dict(nextT=p.END+1),*self.args)

    def test_armed_or_pending(self):
        for delta in (dict(mask=519),dict(nextA=31631047),dict(lead=2),dict(pending=1),
                      dict(flags=6),dict(ticks=256),dict(fifo=1),dict(pc=0x17518),
                      dict(mask3=3),dict(flags3=14),dict(counter=196)):
            self.assertRaises(ValueError,p.quiet_span,self.row|delta,*self.args)

    def test_timer_prices(self):
        b,o=p.quiet_span(self.row,*self.args)
        self.assertRaises(ValueError,p.service,self.front[:-1],b,o)
        self.assertRaises(ValueError,p.service,self.front,b,o+[(9283,31654554,85)])
        self.assertRaises(ValueError,p.service,self.front,b+[(34614,31646426,2000)],o)

    def test_expired_gate(self):
        self.assertRaises(ValueError,p.quiet_span,self.row,*self.args[:2],
                          [p.END+p.rank.grid.t.B_MAX,34021146])
