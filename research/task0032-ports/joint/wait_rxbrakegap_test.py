from unittest import TestCase

from joint import wait_rxbrakegap as q


class BrakeGap(TestCase):
    def price(self,tx,finish=6096,steps=65):
        return q.bound(3195133,3576538,12086,[2215]*steps,577,176,
                       dict(compb=1917,overflow=2109),finish,tx)

    def test_limit(self):
        r = self.price(1800)
        self.assertEqual((r['timer0'],r['probe'],r['off']),(31027,3547418,3553514))
        self.assertEqual(self.price(1800,6096+23023)['margin'],1)
        self.assertRaises(ValueError,self.price,1800,6096+23024)
        self.assertRaises(ValueError,self.price,2075)
        self.assertRaises(ValueError,self.price,-1)
        self.assertRaises(ValueError,self.price,1,6096,64)

    def test_guards(self):
        g = {'long':dict(anchor=[575,629],probe=2082),'short':dict(anchor=[575,629],probe=1982)}
        self.assertEqual(q.step(987,g),2215)
        g['short']['probe'] = 2100
        self.assertEqual(q.step(1051,g),2265)
        self.assertRaises(ValueError,q.step,1052,g)
        self.assertRaises(ValueError,q.step,1051,{'long':g['long']})
