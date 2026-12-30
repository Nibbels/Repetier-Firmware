from unittest import TestCase

from joint import wait_rxn16span as n


class N16Span(TestCase):
    wide = dict(compb=1917,overflow=2109)

    def test_timer0(self):
        self.assertEqual(n.response([555,557,558],563,85,2470),
                         dict(compa=1118,compb=1436,overflow=1521))
        self.assertRaises(ValueError,n.response,[555,557,558],563,85,1752)
        self.assertRaises(ValueError,n.response,[555,557,558],1133,85,2470)

    def calculate(self,post=1448,period=5269,openings=6):
        paths = {'active':dict(afterAnchor=post,minimum=openings)}
        return n.separate(paths,(170,171,173,175,177,179,203),period,self.wide,563,407,85)

    def test_separation(self):
        result = self.calculate()
        self.assertEqual(result['margin'],215)
        self.assertEqual(result['work'],5050)
        self.assertEqual(self.calculate(1662)['margin'],1)
        self.assertRaises(ValueError,self.calculate,1663)
        self.assertRaises(ValueError,self.calculate,openings=5)
        self.assertRaises(ValueError,self.calculate,period=6279)

    def test_input(self):
        for name,pin in n.PINS.items():
            self.assertRaises(ValueError,n.s.load,name,b'{}\n',pin)
