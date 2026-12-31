from unittest import TestCase

from joint import wait_rxforkidlepeakrx as p


class ForkIdlePeakRx(TestCase):
    def setUp(self):
        self.row=dict(packet=256,firstByte=31802175,through=31817534,
                      nextT=31805611,compa=[[31795000,31795000,31795145]],
                      mask=517,pending=0,nextA=None,active0=[],curve='narrow')
        self.clock=dict(heavy=339,service=dict(compa=900,compb=1218,overflow=1303))
        self.wide=[561,563,564,740,797,799]
        pair=dict(toAdvance=364,read=[527,577])
        self.paths=dict(bothNew=pair,bothOld=pair,plain={})

    def test_double(self):
        active=p.paired(self.row,self.paths,self.clock)
        self.assertEqual((active['cap'],active['work'],active['first']),(2469,2181,31806134))
        bad=self.paths|dict(bothNew=dict(toAdvance=652,read=[527,577]))
        self.assertRaises(ValueError,p.paired,self.row,bad,self.clock)

    def test_previous_off(self):
        bad=self.row|dict(compa=[[31803500,31803500,31803665]])
        self.assertRaises(ValueError,p.paired,bad,self.paths,self.clock)

    def test_early_pair(self):
        active=p.paired(self.row,self.paths,self.clock)
        cal=p.rank.grid.calendar(31801380,self.row['through'])
        proof=p.early.reads(self.row,cal,self.clock,self.wide,active)
        self.assertEqual(proof['byRun'],[1251,1509,1648])
        self.assertRaises(ValueError,p.early.reads,self.row,cal,self.clock,self.wide,
                          active|dict(first=self.row['firstByte']))

    def test_no_extra_timer(self):
        base=dict(head=163,full=2560,afterProbe=115)
        paths=dict(bothOld=base|dict(anchor=[684,742]),bothNew=base|dict(anchor=[702,760]),
                   plain=base|dict(anchor=[572,626]))
        args=([p.peak.step(k) for k in (16,17)],paths,self.clock,[176])
        result=p.advance(self.row,*args)
        self.assertEqual(result['margin'],812)
        self.assertRaises(ValueError,p.advance,self.row|dict(through=result['excluded']),*args)
        self.assertRaises(ValueError,p.advance,self.row|dict(mask=519),*args)
