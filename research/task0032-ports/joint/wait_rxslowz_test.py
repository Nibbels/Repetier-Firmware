from unittest import TestCase

from joint import wait_rxslowz as z


class SlowZ(TestCase):
    def setUp(self):
        self.windows=[[136,12933353,12951804],[137,13010208,13026066],[138,13103529,13119322]]
        self.correction=dict(flag=13083174,up=13084461,down=13084545,end=13085209)
        self.states=[[t,step,c,p,int(i!=0),-int(i>=5)]
                     for i,((t,(_,step,_)),c,p) in enumerate(zip(z.STATES.items(),
                          [2,61,57,45,44,43,42,39],[0,1,1,1,0,0,0,0],strict=True))]

    def trial(self):
        return z.separate(self.windows,self.states,self.correction)

    def test_published_after_n137(self):
        self.assertEqual(self.trial()['margin'],2011)
        self.windows[1][-1]=self.states[2][0]
        self.assertRaises(ValueError,self.trial)

    def test_tick_and_target(self):
        for i,k in ((2,3),(6,2),(4,5),(5,5),(1,4),(3,1)):
            self.states[i][k]+=1
            self.assertRaises(ValueError,self.trial)
            self.states[i][k]-=1

    def test_pulse_outside_gap(self):
        self.correction['end']=self.states[5][0]
        self.assertRaises(ValueError,self.trial)

    def test_height(self):
        self.assertEqual(z.geometry(),dict(firstMinusOne=4038,firstMinusTwo=4419))

    def test_unbound(self):
        self.assertRaises(ValueError,z.memory,13028077,bytes(8736))
        self.assertRaises(ValueError,z.linked,bytes(247316))
        self.assertRaises(ValueError,z.capture,[])
