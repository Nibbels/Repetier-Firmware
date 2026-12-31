from unittest import TestCase

from joint import wait_rxforkidleuprx as p


class ForkIdleUpRx(TestCase):
    def setUp(self):
        self.clock=dict(heavy=339,service=dict(compa=900,compb=1218,overflow=1303))
        self.curve=[391,393,394,521,578,580]
        self.a=dict(first=31735575,end=31751176,fee=231)

    def test_lead_and_base(self):
        r=p.spacing(8649,394,900,527,self.clock)
        self.assertEqual((r['sample'],r['untilTimer'],r['off']),(1809,6836,4693))
        self.assertEqual((r['restart'],r['margin']),(2811,2143))

    def test_rearm(self):
        self.assertEqual(p.spacing(8308,394,900,527,self.clock)['restart'],2470)
        self.assertRaises(ValueError,p.spacing,8307,394,900,527,self.clock)
        self.assertRaises(ValueError,p.spacing,8649,485,900,527,self.clock)
        self.assertRaises(ValueError,p.spacing,8649,394,900,527,self.clock|dict(heavy=340))

    def test_prior_off(self):
        row=dict(packet=254,nextA=31676890,pending=0,mask=519,at=31675790,
                 compa=[[31674330,31674333,31674564]],nextT=31688844)
        steps=[p.up.step(3)]
        args=(steps,{},dict(service=dict(compa=1056)))
        result=p.booking(row,*args)
        self.assertEqual(result['end'],31678091)
        self.assertRaises(ValueError,p.booking,row|dict(nextT=result['end']),*args)
        self.assertRaises(ValueError,p.booking,row|dict(pending=1),*args)

    def test_n255(self):
        row=dict(firstByte=31735816)
        cal=p.rank.grid.calendar(31726727,31751175)
        prices=p.reads(row,cal,self.clock,self.curve,self.a)
        self.assertEqual(prices['byRun'],[1219,1358,1442])
        self.assertEqual(prices['cases'],63)
        self.assertRaises(ValueError,p.reads,row,cal,self.clock,[561,563,564,736,793,795],self.a)

    def test_adc_pair(self):
        row=dict(firstByte=31676153)
        cal=p.rank.grid.calendar(31675790,31691512)
        clock=dict(service=dict(compb=1374,overflow=1459))
        curve=[391,393,394,525,582,584]
        stop=dict(first=31676890,end=31678091,fee=145)
        self.assertEqual(p.reads(row,cal,clock,curve,stop)['byRun'],[1086,1299,1438])
        self.assertRaises(ValueError,p.reads,row,cal,clock,curve,stop|dict(end=31691512))
