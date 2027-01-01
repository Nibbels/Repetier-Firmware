"""Boundary controls including the previously observed V1 phase."""
from unittest import TestCase
from parallel.d import grant_wire as w


class Funds(TestCase):
    def test_strict_all_cuts(self):
        for r,i in [(1,0),(0,1),(2,0),(1,1),(0,2)]:
            row = w.bound(16,3,regular=r,idle=i)
            for k in range(14):
                work = 6698+r*285+i*397+219+82*k+232*(k>=8)
                self.assertGreaterEqual(work,row['through']+640*k)
                if k==13:
                    self.assertLess(work,row['through']+1+640*k)
        self.assertEqual(w.check()['threeOfSixteen'][1]['work']-8490,10)

    def test_scope(self):
        self.assertEqual(w.bound(16,3,idle=2)['through']-640,49)
        self.assertEqual(w.bound(17,3,idle=2)['through'],131)
        self.assertLess(w.bound(16,3,regular=1,rx=79)['through'],170)
        self.assertLess(w.bound(16,3)['through'],1)
        self.assertRaises(ValueError,w.bound,2,3)

    def test_b_before_eight(self):
        for t in range(1,641):
            self.assertGreater(t+7*640,4096)
        self.assertLess(1+6*640,4096)
