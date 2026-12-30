from unittest import TestCase

from joint import wait_rxlastx as x
from joint.wait_rxtailx_test import sample


class LastX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(x,k)) for k in range(235,238)]
        self.assertEqual(len(x.STEPS),17)
        self.assertEqual(x.JOIN,(6736,6766))
        self.assertEqual(x.BASE,(6716,6737,6767))
        self.assertEqual([q['period'] for q in shapes],[[2632]*5,[2632]*6,[2632]*6])
        self.assertEqual(x.name(6736,0),'join')
        self.assertEqual(x.name(6737,2),'baseNew')
        self.assertEqual(x.name(6766,0),'roundJoin')
        self.assertEqual(x.name(6767,1),'keepOld')
        self.assertEqual(x.name(6767,2),'keepNew')
        self.assertRaises(ValueError,x.period,6772)
        self.assertRaises(ValueError,x.trajectory,238)

    def test_credit(self):
        self.assertEqual(x.initial(234,6674,40),x.prior.initial(234,6674,40))
        self.assertEqual(x.credit(6771),(14,0,635,False))
        self.assertRaises(ValueError,x.bind,sample(x,237)|dict(lead=13))
        self.assertRaises(ValueError,x.bind,sample(x,237)|dict(mask=519))
        self.assertEqual(sample(x,236)['z'],[249,256,0,-7,-7])
        self.assertEqual(sample(x,237)['z'],[248,256,0,-8,-8])
        self.assertRaises(ValueError,x.bind,sample(x,237)|dict(z=[249,256,0,-7,-7]))
