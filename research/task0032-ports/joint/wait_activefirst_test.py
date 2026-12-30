"""Count all event multiplicities independently of the descending bound."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activefirst as first


def possible(n,own):
    for a in range(n+1):
        for b in range(n+1-a):
            for o in range(n+1-a-b):
                for r in range(n+1-a-b-o):
                    t = own+233*a+850*b+87*o+82*r
                    if (a-1)*2470>t or (b-2)*4096>t or (o-2)*16384>t or (r-4)*640>t:
                        continue
                    yield a+b+o+r,t


class First(TestCase):
    def test_calendar(self):
        for own in (23,24):
            for n in (14,15):
                feasible = list(possible(n,own))
                self.assertEqual(max(feasible),(14,own+2996))
                row = first.bound(n,own)
                self.assertEqual(row['slots'],14)
                self.assertEqual(row['iterations'][-1],own+2996)
                self.assertEqual(row['counts'],(2,2,2,8))
                self.assertEqual(any(k==n for k,_ in feasible),n==14)

    def test_admission(self):
        for via,own in ((696,24),(694,24),(680,24),(678,24)):
            self.assertTrue(first.classify(via,own,640))
            self.assertTrue(first.classify(via,own,via-own-1))
            self.assertFalse(first.classify(via,own,via-own))
        self.assertFalse(first.classify(277,24,640))

    def test_guards(self):
        for bad in ((15,14),(0,10),(False,24),(16,45)):
            self.assertRaises(ValueError,first.bound,*bad)
        for bad in ((680,-1,640),(696,24,False),(696,24,-1),(696,1,640)):
            self.assertRaises(ValueError,first.classify,*bad)
        with patch.object(first,'B',849):
            self.assertRaises(AssertionError,first.bound,15,24)
