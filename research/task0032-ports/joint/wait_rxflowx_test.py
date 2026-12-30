from unittest import TestCase

from joint import wait_rxflowx as x
from joint.wait_rxtailx_test import sample


class FlowX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(x,k)) for k in range(219,235)]
        self.assertEqual(len(x.STEPS),91)
        self.assertEqual(x.JOIN,(6340,6401,6431,6492,6522,6553,6675))
        self.assertEqual(x.BASE,(6290,6310,6341,6402,6432,6493,6523,6554,6576,6604,6676))
        self.assertEqual([set(q['period']) for q in shapes],[{2632}]*16)
        self.assertEqual(x.name(6522,0),'roundJoin')
        self.assertEqual(x.name(6523,1),'keepOld')
        self.assertEqual(x.name(6523,2),'keepNew')
        self.assertRaises(ValueError,x.period,6681)

    def test_credit(self):
        self.assertEqual(x.initial(218,6213,40),x.prior.initial(218,6213,40))
        self.assertEqual(x.credit(6680),(14,0,624,False))
        self.assertRaises(ValueError,x.bind,sample(x,234)|dict(lead=13))
        for packet in (223,233):
            self.assertEqual(sample(x,packet)['mask'],519)
            self.assertRaises(ValueError,x.bind,sample(x,packet)|dict(mask=517))

    def test_correction(self):
        self.assertEqual(sample(x,223)['z'],[250,256,0,-6,-6])
        self.assertEqual(sample(x,224)['z'],[249,256,0,-7,-7])
        self.assertRaises(ValueError,x.bind,sample(x,224)|dict(z=[250,256,0,-6,-6]))
