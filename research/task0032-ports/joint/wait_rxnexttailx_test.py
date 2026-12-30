from unittest import TestCase

from joint import wait_rxnexttailx as x
from joint.wait_rxtailx_test import sample


class NextTailX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(x,k)) for k in range(159,176)]
        self.assertEqual(len(x.STEPS),81)
        self.assertEqual(x.JOIN,(4511,4724,4846))
        self.assertEqual(x.BASE,(4512,4532,4558,4641,4702,4748,4776,4809,4847,4870,4898))
        self.assertEqual([set(q['period']) for q in shapes[:14]],[{3080}]*6+[{3060}]*8)
        self.assertEqual(shapes[14]['period'],[3095,3121,3135,3135,3135])
        self.assertEqual([set(q['period']) for q in shapes[-2:]],[{3135}]*2)
        self.assertRaises(ValueError,x.name,4847,256)
        for k in (4508,4633,4838,4843,4902):
            self.assertRaises(ValueError,x.period,k)

    def test_brake(self):
        self.assertEqual(x.initial(158,4484,36),x.prior.initial(158,4484,36))
        self.assertEqual(x.energy(4634)-x.energy(4633),344025)
        self.assertEqual(x.energy(4843)-x.energy(4844),367136)
        self.assertEqual(x.energy(4844)-x.energy(4845),457140)
        self.assertEqual(x.name(4844,0),'fall')
        self.assertEqual(x.name(4845,0),'brake')
        self.assertEqual(x.name(4846,0),'roundJoin')
        self.assertEqual(x.name(4847,1),'keepOld')
        self.assertEqual(x.name(4847,2),'keepNew')
        self.assertEqual(x.credit(4901),(12,0,418,False))
        self.assertRaises(ValueError,x.bind,sample(x,173)|dict(braking=0))
        self.assertRaises(ValueError,x.bind,sample(x,173)|dict(rate=5229))

    def test_position(self):
        self.assertEqual(sample(x,172)['z'],[254,256,0,-2,-2])
        self.assertEqual(sample(x,173)['z'],[253,256,0,-3,-3])
        self.assertRaises(ValueError,x.bind,sample(x,173)|dict(z=[254,256,0,-2,-2]))
        self.assertRaises(ValueError,x.bind,sample(x,173)|dict(z=[253,256,0,-3,-2]))
        self.assertRaises(ValueError,x.bind,sample(x,173)|dict(xyz=[3471,0,254]))
