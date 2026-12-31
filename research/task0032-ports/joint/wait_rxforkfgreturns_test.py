from unittest import TestCase
from joint import wait_rxforkfgreturns as p


class ReturnBoundaries(TestCase):
    def setUp(self):
        self.timer=[26400468,26400468,26402454]
        self.a=[26401306,26401450,26401681]
        self.row=dict(at=26402456,irq=0,last17=self.timer,compa=[self.a])
        self.history={self.row['at']:self.row}
        self.events={25:[[26401397,26401689,26401771]]}

    def test_return(self):
        self.assertEqual(p.opening(self.history,17,self.timer,None),self.row)
        self.assertIsNone(p.opening(self.history,21,self.a,self.timer))
        nested=dict(at=26401686,irq=1,last17=self.timer[:2],compa=[self.a])
        history={nested['at']:nested}
        self.assertEqual(p.opening(history,21,self.a,self.timer),nested)
        self.assertRaises(ValueError,p.opening,history,21,self.a,None)
        self.assertRaises(ValueError,p.opening,history,21,self.a,[0,1,26402454])

    def test_missing(self):
        args=[self.history,self.events,200,21,self.a,self.timer]
        self.assertEqual(p.exception(*args)['confirmed'],26402456)
        for i,value in ((0,{}),(1,{25:[[26401397,26401690,26401771]]}),(2,275),(3,17),(5,None)):
            bad=args[:]
            bad[i]=value
            self.assertRaises(ValueError,p.exception,*bad)
