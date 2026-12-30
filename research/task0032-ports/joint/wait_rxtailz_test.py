from unittest import TestCase
from joint import wait_rxtailz as z


class TailZ(TestCase):
    def setUp(self):
        self.windows=[[154,14420473,14437911],[155,14502017,14517782],[156,14581766,14599985]]
        self.pulse=dict(flag=14565089,up=14566003,down=14566087,end=14567087)

    def test_gap(self):
        self.assertEqual(z.gap(155,self.windows,self.pulse),[19652,14679])
        self.windows[1][-1]+=19652
        self.assertRaises(ValueError,z.gap,155,self.windows,self.pulse)

    def test_edges(self):
        for key in ('flag','down','end'):
            self.assertRaises(ValueError,z.gap,155,self.windows,self.pulse|{key:14567979})

    def test_levels(self):
        self.assertEqual(z.levels(),{-1:4038,-2:4419,-3:4800,-4:5181})
        for n,(k,level,prior,after) in z.POINTS.items():
            self.assertGreaterEqual(prior[1],z.levels()[level-1])
            self.assertLess(after[1],z.levels()[level-2])
            self.assertRaises(ValueError,z.sample,prior,bytes(8736),level,k)
