from unittest import TestCase

from joint import wait_rxhighspan as h


class HighSpan(TestCase):
    clock=dict(wide=[555,557,558,734,791,793],inside=[240,242,244,349,406,408],
               service=dict(compb=1212,overflow=1297))
    proof=dict(prices=[555,557,558,626,791,793])

    def test_triples(self):
        for n,start,p,j,expected in ((84,7724816,7726797,7823,12),(90,8310467,8315028,7859,14)):
            first=h.step.grid.TIMES[n-77]
            b,o=h.step.grid.calendar(start,first+15359)
            clock=self.clock|dict(pulse=p,off=p+h.rx.GAP)
            i=28776 if n==84 else 28920
            allowed=((i,270),(j,80))
            row=h.step.reads(first,(b,o),clock,self.proof,allowed)
            self.assertEqual(row['critical'],list(range(expected,expected+4)))
            self.assertEqual(row['byRun'],[1238,1485,1569])
            self.assertRaises(ValueError,h.step.reads,first,(b,o),clock,self.proof)
            self.assertRaises(ValueError,h.step.reads,first,(b,o),clock,None,allowed)
            self.assertRaises(ValueError,h.refine,n,{},([q for q in b if q[0]!=i-1],o),[],clock,start)

    def test_adcs(self):
        for first,start,p,fee,limits in ((7820328,7819210,7834461,496,[1251,1509,1648]),
                                          (8216666,8215921,8228518,498,[1253,1511,1650])):
            cal=h.step.grid.calendar(start,first+15359)
            service=dict(compb=873+fee,overflow=958+fee)
            clock=self.clock|dict(pulse=p,off=p+h.rx.GAP,service=service)
            row=h.step.reads(first,cal,clock,None)
            self.assertEqual(row['byRun'],limits)
            self.assertEqual(row['critical'],[])
            self.assertRaises(ValueError,h.step.reads,first,cal,clock|dict(off=first),None)

    def test_no_e(self):
        cal=h.step.grid.calendar(8118741,8134264)
        clock=self.clock|dict(pulse=8134265,off=8134265)
        row=h.step.reads(8118905,cal,clock,None)
        self.assertEqual(row['byRun'],[1025,1283,1422])
        for kind in (145,231):
            self.assertEqual(row['classes'][kind],[0]*3)

    def test_later_flag(self):
        b,o=h.step.grid.calendar(8310467,8329449)
        self.assertRaises(ValueError,h.refine,90,{'join':{}},(b,o),[],dict(booking=2591),8310467)
