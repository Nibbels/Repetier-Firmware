from unittest import TestCase

from joint import wait_rxrisex as x
from joint.wait_rxtailx_test import sample


class RiseX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(x,k)) for k in range(188,203)]
        self.assertEqual(len(x.STEPS),77)
        self.assertEqual(x.JOIN,(5303,5364,5425,5517,5547,5730))
        self.assertEqual(x.BASE,(5304,5342,5365,5426,5518,5579,5731))
        self.assertEqual([set(q['period']) for q in shapes],[{2761}]*7+[{2700}]*7+[{2668}])
        self.assertEqual(x.name(5730,0),'join')
        self.assertEqual(x.name(5731,1),'baseOld')
        self.assertEqual(x.name(5731,2),'baseNew')
        self.assertRaises(ValueError,x.period,5700)

    def test_credit(self):
        self.assertEqual(x.initial(187,5265,40),x.prior.initial(187,5265,40))
        self.assertEqual(x.credit(5732),(13,0,515,False))
        self.assertEqual(x.energy(5274)-x.energy(5273),457140)
        self.assertEqual(x.energy(5487)-x.energy(5486),457140)
        self.assertEqual(x.energy(5701)-x.energy(5700),457140)
        self.assertRaises(ValueError,x.bind,sample(x,202)|dict(lead=14))

    def test_off_and_z(self):
        for packet in (194,199,200):
            self.assertEqual(sample(x,packet)['mask'],519)
            self.assertRaises(ValueError,x.bind,sample(x,packet)|dict(mask=517))
        self.assertEqual(sample(x,196)['z'],[252,256,0,-4,-4])
        self.assertEqual(sample(x,197)['z'],[251,256,0,-5,-5])
        self.assertRaises(ValueError,x.bind,sample(x,197)|dict(z=[252,256,0,-4,-4]))
