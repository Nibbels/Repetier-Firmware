from unittest import TestCase

from joint import wait_rxrepeatspan as r


class RepeatSpan(TestCase):
    paths=dict(join=dict(minFull=3275),baseOld=dict(read=[527,581]),baseNew=dict(read=[527,581]))
    clock=dict(booking=2744,flags=[301],service=dict(compb=1368,overflow=1453))
    cal=([(29023,1857,339),(29024,5953,495)],[(7885,5889,80)])
    minimum=[499,232,82]

    def test_lower(self):
        floor=r.floor(0,self.paths,self.clock,self.cal,self.minimum)
        self.assertEqual(floor,dict(own=3802,pulse=4663,off=7216,delay=2553))
        self.assertEqual(floor['off']-9*640-1246,210)

    def test_full_prior_work(self):
        for short in (3000,3065):
            self.assertRaises(ValueError,r.floor,0,self.paths|dict(join=dict(minFull=short)),
                              self.clock,self.cal,self.minimum)
        for key in (dict(flags=[0]),dict(booking=2743),dict(service=dict(compb=2246))):
            self.assertRaises(ValueError,r.floor,0,self.paths,self.clock|key,self.cal,self.minimum)
        for prices in ([499,233,82],[499,232,83]):
            self.assertRaises(ValueError,r.floor,0,self.paths,self.clock,self.cal,prices)

    def test_pair(self):
        b,o=self.cal
        for calendar in ((b[:1]+[(29024,5952,495)],o),(b,[(7885,5889,85)]),(b[1:],o)):
            self.assertRaises(ValueError,r.floor,0,self.paths,self.clock,calendar,self.minimum)
        self.assertRaises(ValueError,r.triple,94,self.paths,self.cal,[],self.clock,0)

    def test_previous_b(self):
        for n in (92,95,96):
            i,j=r.PAIRS[n]
            cal=([(i-1,904,345),(i,5000,270)],[(j,4936,80)])
            self.assertRaises(ValueError,r.triple,n,{},cal,[],self.clock,0)
