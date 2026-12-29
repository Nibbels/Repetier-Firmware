"""Finite-grid and independent order checks for the two-clock frontier."""
from itertools import product
from random import Random
import unittest

import solo_auto_frontier as f


class Thresholds(unittest.TestCase):
    def test_domain(self):
        rand = Random(2995)
        ticks = [1,2,3,7,8,9,10,2530,2531]
        for _ in range(150):
            data = [(rand.choice(ticks),rand.choice(ticks)) for _ in range(rand.randrange(15))]
            first = rand.choice(ticks)
            bad = f.corners(data)
            good = f.sufficient(bad,first)
            for x,y in product(ticks,repeat=2):
                allowed = x>=first and f.covered(data,x,y)
                self.assertEqual(allowed,any(x>=u and y>=v for u,v in good))
            for a,t in good:
                self.assertTrue(f.covered(data,a,t))
                if a>first:
                    self.assertFalse(f.covered(data,a-1,t))
                if t>1:
                    self.assertFalse(f.covered(data,a,t-1))

    def test_missed_before_either_timer(self):
        # 84 + 1163 + 33 == 1280, exactly on the strict deadline.
        self.assertEqual(f.failures((1163,)*7,(1,1163),739,84,1,7),
                         {(f.LIMIT,f.LIMIT):7})
        self.assertEqual(f.sufficient(((f.LIMIT,f.LIMIT),)),())

    def test_two_services(self):
        # A is selected at 1084 and then the new Timer1 at 1319.
        times = (1000,1174,1175,1176,1177,1178,1179)
        rect = f.failures(times,(1,1002),739,84,1,f.chain.COMMON)
        self.assertIn((1084,1319),rect)
        self.assertFalse(f.covered(rect,1084,1319))
        self.assertTrue(f.covered(rect,1085,1320))

    def test_disarm(self):
        for j in range(3):
            for i in range(8):
                self.assertEqual(f.e_slots(0xf08c,j,i,None),j)
                self.assertEqual(f.e_slots(0x2b4f6,j,i,None),j+1 if i else 7)
                self.assertEqual(f.e_slots(0xf086,j,i,None),7)
                self.assertEqual(f.e_slots(0x27810,j,i,None),7)
                self.assertEqual(f.e_slots(0x27810,j,i,1),j+1 if i else 7)
                self.assertEqual(f.e_slots(0x33070,j,i,None),0)
        args=((1000,1174,1175,1176,1177,1178,1179),(1,1002),739,84,1,f.chain.COMMON)
        self.assertIn((1084,1319),f.failures(*args,1))
        self.assertNotIn((1084,1319),f.failures(*args,0))

    def test_orders(self):
        rand = Random(10196)
        for _ in range(200):
            times = tuple(sorted(rand.randrange(1,2700) for i in range(7)))
            i = rand.randrange(8)
            when = i, 0 if i==7 else rand.randint(1,times[i])
            args = (times,when,rand.choice((739,850,808)),rand.choice((74,84)),
                    rand.choice((1,1450,2531)),rand.getrandbits(16384),rand.randrange(8))
            a,b = f.failures(*args),f.independent(*args)
            self.assertTrue(f.dominates(a,b) and f.dominates(b,a))


if __name__ == '__main__':
    unittest.main()
