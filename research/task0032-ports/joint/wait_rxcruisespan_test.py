from unittest import TestCase

from joint import wait_rxcruisespan as p


class CruiseSpan(TestCase):
    prices = [555,557,558,734,791]
    service = dict(compb=1917,overflow=2109)

    def test_deadlines(self):
        self.assertEqual(p.reads(self.prices,584,504),[1259,1517,1656])
        self.assertEqual(p.reads(self.prices,604,504)[0],1279)
        self.assertRaises(ValueError,p.reads,self.prices,605,504)
        self.assertRaises(ValueError,p.reads,self.prices,584,585)
        self.assertRaises(ValueError,p.reads,self.prices[:4]+[1055],584,504)

    def test_paired(self):
        carry,span = p.horizon(self.service)
        self.assertEqual((carry,span),(2109,3995))
        self.assertEqual(p.horizon(dict(compb=2145,overflow=2109))[1],4031)
        self.assertRaises(ValueError,p.horizon,dict(compb=2146,overflow=2109))
        flags = p.grid.calendar(2323713-carry,2573248)
        self.assertEqual(p.bounds(flags,span),(504,(27456,2327258,7493,584)))
        self.assertRaises(ValueError,p.bounds,([(1,65,270)],[(2,0,85)]),span)

    def test_strict_separation(self):
        def check(off,next_flag):
            return p.cover(2323713,2571329,off,next_flag,self.service,self.prices)
        self.assertEqual(check(2323712,2573249)['through'],2573248)
        self.assertRaises(ValueError,check,2323713,2573249)
        self.assertRaises(ValueError,check,2245911,2573248)

    def test_pins(self):
        for name,pin in p.PINS.items():
            self.assertRaises(ValueError,p.s.load,name,b'{}\n',pin)
