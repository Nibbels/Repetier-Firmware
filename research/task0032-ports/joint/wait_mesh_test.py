"""Numerical controls for X44 measured meshes and the queue threshold."""
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
import unittest

from joint import wait_mesh as mesh


class Mesh(unittest.TestCase):
    def test_rounding(self):
        for ref in (-mesh.MAX_REF,-3355443+1280000,-50,0,50,3355443-1280000,3276649):
            for manual in (-10000,-2,0,10000):
                for s in range(301):
                    fine = ref+128*(manual+s)
                    exact = (Decimal(fine)/100).to_integral_value(rounding=ROUND_HALF_UP)
                    self.assertEqual(mesh.offset(s,ref,manual),exact)
        for args in ((301,),(-1,),(0,True),(0,mesh.MAX_REF+1),(0,0,-10001)):
            self.assertRaises(ValueError,mesh.offset,*args)

    def test_spans(self):
        for a,b in ((0,-65535),(-65535,0),(-317,-17),(-17,-317),(0,0)):
            self.assertEqual(mesh.interpolate(a,b,0,0),a)
            for w in (1,3,300,65535,65536,2**32-1):
                for d in (0,1,w//2,w-1,w):
                    self.assertEqual(mesh.interpolate(a,b,d,w),a+int(Fraction((b-a)*d,w)))
        # X then Y, truncating the signed difference separately each time.
        front = mesh.interpolate(0,-10,1,3)
        back = mesh.interpolate(-10,-5,1,3)
        self.assertEqual((front,back,mesh.interpolate(front,back,2,5)),(-3,-9,-5))
        for args in ((1,0,0,0),(0,-65536,1,1),(0,-1,2,1),(0,-1,0,2**32)):
            self.assertRaises(ValueError,mesh.interpolate,*args)

    def test_fade(self):
        self.assertEqual([mesh.shape(-322,z,1280,322) for z in (-1,0,1,1280,1281,4500,7720)],
                         [13,-309,-322,-322,-321,-161,0])
        self.assertEqual([mesh.shape(0,z,1,0) for z in (-1,0,1)], [13,13,0])
        for relief in (1,77,320,65534):
            for local in (-relief,-1,0):
                for z in (2,1+relief,1+10*relief,20*relief):
                    self.assertEqual(mesh.shape(local,z,1,relief),
                                     int(Fraction(local*(1+20*relief-z),20*relief)))

    def test_boundary(self):
        self.assertEqual(mesh.interval(77),(-77,243))
        self.assertEqual(mesh.interval(90,positive=True),(-90,230))
        self.assertEqual(mesh.interval(76,manual=-2),(-79,241))
        self.assertEqual(mesh.interval(307,300,300),(77,397))
        self.assertEqual(mesh.interval(65534,reference=3276649),(-32768,33010))
        for args in ((-1,),(77,1,0),(77,0,301),(0,0,0,3276650),(1,0,0,-3276800)):
            self.assertRaises(ValueError,mesh.interval,*args)
        for candidate in (mesh.interval(77),mesh.interval(76,manual=-2),mesh.interval(307,300,300)):
            a,b = candidate
            for goal in range(a,b+1):
                for applied in range(a,b+1):
                    self.assertFalse(mesh.sense.delays(goal,applied,True,False))
                    following = applied+(goal>applied)-(goal<applied)
                    self.assertTrue(a<=following<=b)

    def test_exclusions(self):
        for a,b in (mesh.interval(78),mesh.interval(77,manual=-2),mesh.interval(308,300,300)):
            self.assertTrue(mesh.sense.delays(b,a,True,False))
        self.assertTrue(mesh.sense.delays(397,0,True,False))  # inherited zero outside [77,397]
        self.assertTrue(mesh.sense.delays(0,1,False,False))
        self.assertFalse(mesh.sense.delays(0,321,True,False))
        self.assertTrue(mesh.sense.delays(-322,-1,True,False))
        self.assertFalse(mesh.sense.delays(-322,-2,True,False))


if __name__=='__main__':
    unittest.main()
