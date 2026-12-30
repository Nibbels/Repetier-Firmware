from unittest import TestCase

from joint import wait_rxrunx as x
from joint.wait_rxtailx_test import sample


class RunX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(x,k)) for k in range(203,219)]
        self.assertEqual(len(x.STEPS),88)
        self.assertEqual(x.JOIN,(5761,5882,5913,5943,5974,6004,6035,6065,6096,6126,6157,6218))
        self.assertEqual(x.BASE,(5802,5822,5883,5944,5975,6005,6036,6097,6158))
        self.assertEqual([set(q['period']) for q in shapes],[{2668}]*5+[{2668,2659}]+[{2632}]*10)
        self.assertEqual(shapes[5]['period'],[2668]*5+[2659])
        self.assertRaises(ValueError,x.period,5914)

    def test_ramp(self):
        self.assertEqual(x.initial(202,5727,40),x.prior.initial(202,5727,40))
        self.assertEqual(x.name(5913,0),'riseJoin')
        self.assertRaises(ValueError,x.name,5913,-1)
        self.assertEqual(x.energy(5913),5999**2)
        self.assertEqual(x.energy(5914),5999**2+457140)
        self.assertEqual(x.energy(5915),5999**2+914280)
        self.assertEqual(x.energy(5916),6080**2)
        join=x.cadence(*x.locate(5913),5913)
        self.assertEqual((join['braking'],join['rate'],join['completed']),(0,6036,5999))
        self.assertEqual(x.credit(5914),(13,0,535,True))
        self.assertEqual(x.credit(5915),(14,0,536,True))
        self.assertEqual(x.credit(6218),(14,0,570,False))
        self.assertRaises(ValueError,x.bind,sample(x,209)|dict(lead=13))

    def test_correction(self):
        self.assertEqual(x.name(6001,1,True),'zPlain')
        self.assertEqual(x.name(6002,1,'wait'),'waitPlain')
        self.assertEqual(x.name(6004,1,True),'zRoundJoin')
        self.assertEqual(x.name(6004,1,'wait'),'waitRoundJoin')
        self.assertEqual(x.name(6005,1,True),'zKeepOld')
        self.assertEqual(x.name(6005,2,'wait'),'waitKeepNew')
        self.assertEqual(x.name(6006,2,True),'zRound')
        self.assertEqual(len(list(x.section.trials(211))),13)
        self.assertRaises(ValueError,x.name,6032,2,True)
        self.assertRaises(ValueError,x.name,6004,2,'pulse')
        self.assertEqual(sample(x,211)['z'],[251,256,0,-5,-5])
        self.assertEqual(sample(x,212)['z'],[250,256,0,-6,-6])
        self.assertRaises(ValueError,x.bind,sample(x,211)|dict(z=[251,256,0,-6,-5]))
