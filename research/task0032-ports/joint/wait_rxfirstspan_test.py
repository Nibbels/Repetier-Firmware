from unittest import TestCase

from joint import wait_rxfirstspan as p


class FirstSpan(TestCase):
    def setUp(self):
        self.prices = [604,606,608,779,836]
        self.single = [434,436,438,564,621]
        self.raster = p.raster(self.prices)

    def test_adc_needs_separation(self):
        self.assertEqual(self.raster,dict(compb=1187,overflow=1273,span=3159))
        self.assertEqual(p.deadlines(self.prices,self.single),[1221,1561,1700])
        self.assertRaises(AssertionError,p.deadlines,self.prices,self.prices)
        self.assertEqual(p.separation(4600,4688,1395,225,self.raster),4408)

    def test_strict_limits(self):
        test = p.separation
        self.assertRaises(ValueError,test,4600,4600,1395,225,self.raster)
        self.assertRaises(ValueError,test,4600,4688,1587,225,self.raster)
        self.assertRaises(ValueError,test,4600,4688,1395,225,self.raster|{'overflow':11784})
        self.assertRaises(ValueError,test,4600,4688,1395,225,self.raster|{'compb':3592})
        self.assertEqual(p.wall(2142,8192),6960)
        self.assertRaises(ValueError,p.wall,3374,8192)
        self.assertRaises(ValueError,p.wall,2142,0)

    def test_anchor(self):
        common = dict(full=2142,head=163,afterProbe=115)
        paths = [common|dict(anchor=[a,a]) for a in (689,575)]
        result,flags = p.movement(944809,paths,p.fg.CURVE,p.grid.END)
        self.assertEqual(result,dict(count=30,excluded=1178294,wall=6960,lag=723))
        self.assertEqual(flags[25],1153249)
        self.assertEqual(flags[29],1173437)
        paths[1]['afterProbe'] = 128
        self.assertRaises(AssertionError,p.movement,944809,paths,p.fg.CURVE,p.grid.END)

    def test_checked_reports(self):
        for name,pin in p.PINS.items():
            self.assertRaises(ValueError,p.s.load,name,b'{}\n',pin)
