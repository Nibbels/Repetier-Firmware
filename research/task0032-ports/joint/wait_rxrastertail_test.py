from unittest import TestCase

from joint import wait_rxrastertail as t


class RasterTail(TestCase):
    def calculate(self,post=1500,prior=345,service=t.WIDE,cap=t.CAP):
        return t.bound(post,170,172,prior,service,cap)

    def test_refine(self):
        self.assertEqual(self.calculate()['upper'],[5093,4217,4051])
        self.assertEqual(self.calculate()['minimumPeriod'],4056)
        self.assertEqual(self.calculate(prior=407)['minimumPeriod'],4118)
        self.assertEqual(t.serial(4479)+166,t.serial(4480))

    def test_trial(self):
        self.assertEqual(self.calculate(post=1656)['first'],5249)
        self.assertRaises(ValueError,self.calculate,post=1657)
        self.assertRaises(ValueError,self.calculate,prior=564)
        self.assertRaises(ValueError,self.calculate,cap=-1)
        self.assertRaises(ValueError,self.calculate,post=True)

    def test_old_flags(self):
        for key,distance in [('compb',8192),('overflow',16384)]:
            edge = distance-t.CAP-753
            self.assertEqual(self.calculate(service=t.WIDE|{key:edge-1})['last'],753)
            self.assertRaises(ValueError,self.calculate,service=t.WIDE|{key:edge})

    def test_apply(self):
        proof = self.calculate()|dict(post=1500,front=170,third=172)
        path = dict(minimum=6,fresh=[170,171,172],afterAnchor=1500)
        def apply(period=4056,row=path,front=170,service=t.WIDE):
            return t.verify({'inner':row},[front],period,service,proof)
        self.assertEqual(apply(),1)
        self.assertEqual(apply(4184),129)
        self.assertRaises(ValueError,apply,4055)
        self.assertRaises(ValueError,apply,service=t.WIDE|dict(compb=1918))
        self.assertRaises(ValueError,apply,front=171)
        for override in (dict(minimum=5),dict(fresh=[170,171]),dict(fresh=[170,171,173]),
                         dict(afterAnchor=1501)):
            self.assertRaises(ValueError,apply,row=path|override)

    def test_pins(self):
        for name,pin in t.PINS.items():
            self.assertRaises(ValueError,t.s.load,name,b'{}\n',pin)
