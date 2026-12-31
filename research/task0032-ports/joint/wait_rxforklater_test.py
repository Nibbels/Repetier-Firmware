from unittest import TestCase
from joint import wait_rxforklater as later


class Later(TestCase):
    def test_exact_membership(self):
        packs=later.PACKETS
        self.assertEqual(packs[200],[n for n in range(259,274) if n!=262])
        self.assertEqual(packs[275],list(range(260,274)))
        self.assertEqual(packs[500],list(range(258,274)))
        self.assertEqual([sum(map(later.flat.size,a)) for a in packs.values()],[276,276,320])

    def test_short_suffix(self):
        self.assertEqual([later.offset(n) for n in (238,270,271,272,273)],[4974,5678,5700,5710,5720])
        self.assertRaises(ValueError,later.offset,274)

    def test_strict_separation(self):
        prior=[271,271,0,1000]
        window=[272,272,3560,9320]
        row=dict(packet=272,at=2920,firstByte=3560,through=11239,reads=5710,received=5710)
        self.assertEqual(later.entry(row,prior,window),(5710,10))
        for bad in (dict(at=2919),dict(through=11238),dict(reads=5709),dict(received=5711)):
            self.assertRaises(ValueError,later.entry,row|bad,prior,window)
        self.assertRaises(ValueError,later.entry,row,prior,[272,273,3560,9320])
        self.assertRaises(ValueError,later.entry,row,prior,[272,272,3560,9960])

    def test_delayed_correction(self):
        event=dict(first=8229,owner=8255,flag=500,ret=601,level=-4)
        pulse=dict(packet=264,x=8255,flag=500,up=550,down=600,level=-4)
        gate=dict(owner=8255,threshold=8229,flag=500,margin=1)
        shape=dict(level=-5,through=499,needsZTiming=True,zTiming=gate)
        later.height(264,shape,event,pulse)
        for bad in (dict(through=500),dict(level=-4),dict(zTiming=gate|dict(margin=0))):
            self.assertRaises(ValueError,later.height,264,shape|bad,event,pulse)
        self.assertRaises(ValueError,later.height,264,shape,event,pulse|dict(down=601))
        after=dict(level=-4,at=602,needsZTiming=False)
        later.height(265,after,event,pulse)
        self.assertRaises(ValueError,later.height,265,after|dict(at=601),event,pulse)

    def test_n258_one_tick_limit(self):
        flag=31949530
        pair=([(34688,flag,493)],[(9301,flag-64,80)])
        fees=[(34688,493),(9301,80)]
        wide=[555,557,558,734,791,793]
        for lead,price in ((308,1261),(290,1279),(289,1280)):
            self.assertEqual(later.flat.carried(flag+lead,14,pair,fees,wide),price)

    def test_report_inputs(self):
        self.assertRaises(ValueError,later.run,None)
        self.assertRaises(ValueError,later.branch,200,None,None,None,{'motion200':{}})
