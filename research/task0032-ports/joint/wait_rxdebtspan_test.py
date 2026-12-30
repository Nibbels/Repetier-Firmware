import unittest

from joint import wait_rxdebtspan as d


class AfterWrap(unittest.TestCase):
    def test_mask(self):
        for n in (81,82):
            row = dict(packet=n,mask=517,nextA=None)
            self.assertIsNone(d.off(row,{},[]))
            self.assertRaises(ValueError,d.off,row|dict(mask=519),{},[])

    def test_feature_and_disable(self):
        row = dict(packet=83,mask=519,nextA=7591962,at=7590407,
                   compa=[[7589402,7589402,7589633]],pending=0,ticks=256)
        service = dict(compa=900)
        o = [(7815,7602842,80)]
        self.assertEqual(d.off(row,service,o),7593007)
        self.assertRaises(ValueError,d.off,row,service,[(7815,7593007+1886,80)])
        for k in ('mask','ticks','pending','nextA'):
            self.assertRaises(ValueError,d.off,row|{k:1},service,o)

    def test_clocks(self):
        wide = [555,557,558,734,791,793]
        self.assertEqual(d.costs(wide,339,350,None),[1025,1283,1422])
        self.assertEqual(d.costs(wide,345,350,7593007),[1165,1423,1562])
        self.assertRaises(ValueError,d.costs,wide,460,460,7593007)
