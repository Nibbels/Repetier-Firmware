from unittest import TestCase
from joint import wait_outlay as o


class Budget(TestCase):
    def test_domain(self):
        for h in (0,-1,12107,True):
            with self.assertRaises(ValueError):
                o.service(h,(),())
        for arg in ((7,0,0,0),(1,True,0,0),(0,0,-1,0)):
            with self.assertRaises(ValueError):
                o.elapsed(*arg)
        with self.assertRaises(ValueError):
            o.service(100,(0,),(180,))

    def test_left_carry_and_open_right(self):
        self.assertEqual(o.service(1,(),())['b'],[423])
        for grid,index in ((-13568,1),(-9472,2),(-5376,3)):
            self.assertEqual(len(o.service(grid-o.CUT,(),())['b']),index)
            self.assertEqual(len(o.service(grid-o.CUT+1,(),())['b']),index+1)
        self.assertEqual(o.service(-13632-o.CUT,(),())['overflow'],0)
        self.assertEqual(o.service(-13631-o.CUT,(),())['overflow'],1)

    def test_short_and_single_long(self):
        r = o.bound(12106,(1716,1570,1405),(180,231),214)
        self.assertEqual(r['times'][:3],[3840,11763,11637])
        self.assertEqual(r['longTicks'],8563)
        self.assertEqual(r['longRx'],17)
        self.assertEqual(r['coarse'],12198)
        self.assertEqual(r['rx'],22)
        self.assertEqual(r['coarse']-r['times'][1],5*(82+5))
        self.assertEqual(r['times'][2],4*640+2*74+34*5+214+8545)

    def test_prefix_minimality(self):
        for timer,advance,last in (((),(),-10304),((1405,),(),-8187),
                                   ((1716,1570),(180,231),-5532),
                                   ((1716,1570,1405),(180,231),-3433)):
            r = o.first(timer,advance,214)
            self.assertEqual(r['latest'],last)
            self.assertGreater(r['margin'],0)
            self.assertLessEqual(o.bound(r['horizon']-1,timer,advance,214)['margin'],0)

    def test_broader_service_control(self):
        self.assertIsNone(o.first((1716,1570,1405),(231,)*3,214))
        self.assertEqual(o.bound(12106,(1716,1570,1405),(231,)*3,214)['margin'],-31)
        self.assertEqual(o.bound(12106,(1716,1046,1405),(231,)*5,214)['margin'],108)
