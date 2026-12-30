from unittest import TestCase

from joint import wait_rxsecondgap as p


class SecondGap(TestCase):
    def setUp(self):
        paths = {name:dict(anchor=[0,a],probe=t) for name,a,t in (
            ('first',747,2027),('long',625,1905),('short',625,1805))}
        self.steps = [p.interval(i,paths) for i in range(1,351)]
        self.first = (944809,954646)
        self.args = (self.first,2323713,self.steps,586,18704,[176,398])

    def test_calendar(self):
        self.assertEqual(p.timer0(944809,2323713),(84106,52144))
        self.assertRaises(ValueError,p.timer0,944809,p.prior.END+1)
        self.assertRaises(ValueError,p.timer0,944809,127771904-p.v.C)
        self.assertRaises(AssertionError,p.timer0,942528,2323713)

    def test_two_windows(self):
        self.assertEqual(sum(self.steps),1065446)
        self.assertEqual(self.steps[-1],2038)
        row = p.budget(*self.args)
        self.assertEqual((row['x238'],row['x351'],row['read']),(1972154,2302272,2303256))
        self.assertEqual((row['off'],row['reserve']),(2321960,1753))
        self.assertEqual(p.budget(*self.args,532)['reserve'],73)
        self.assertRaises(ValueError,p.budget,*self.args,533)
        self.assertRaises(ValueError,p.budget,*self.args[:-1],[398,398])
        self.assertRaises(ValueError,p.budget,*self.args,-1)

    def test_inputs(self):
        self.assertRaises(ValueError,p.transmit,b'{}\n',0)
        for name,pin in p.PINS.items():
            self.assertRaises(ValueError,p.s.load,name,b'{}\n',pin)
