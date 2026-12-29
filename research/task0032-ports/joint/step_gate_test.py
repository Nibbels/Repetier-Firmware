"""Go from the previous B through each of the 16,384 timer positions."""
from itertools import product
import unittest

from joint import step_gate as gate


class HeaterPredecessor(unittest.TestCase):
    def test_intervals(self):
        for (rx,h),quiet in product(((691,1523),(968,1206),(770,1206),(769,1206),
                                     (128,0),(968,311)),(False,True)):
            mask = gate.possible(rx,h,quiet=quiet)
            for phase in range(1,16385):
                b = (phase+63)%4096+1
                q = ((b-64-phase)//4096-1)%4
                cost = ((582,691,651,651) if quiet else (728,837,797,797))[q]
                price = (728,837,797,797)[q]
                span = 4096-b
                recent = 373<=span<=min(h,312)+177+cost+82+(85 if q==0 else 82)
                old = q==0 and rx>=770 and 494<=span<=h+426-64
                prev = 373<=span<=h+177+price+164
                possible = min(b,phase)>=1532 and prev and (recent or old)
                self.assertEqual(possible,bool(mask & (1<<(phase-1))))

    def test_shortcut(self):
        short = gate.eligible(691,1523)
        long = gate.eligible(968,1206)
        self.assertEqual((short.bit_count(),long.bit_count()),(3702,4032))
        self.assertFalse(short & ~long)
        self.assertEqual(gate.eligible(769,1206),short)
        self.assertEqual(gate.eligible(770,1206),long)
        self.assertRaises(AssertionError,gate.possible,968,1207)
        early = gate.s.phase.visible(2,2527)
        self.assertFalse(long & early)
        self.assertTrue(long & gate.s.phase.visible(2,2528))
        check = {'first':{(1122,871):early,(1039,871):gate.g.COMMON},
                 'second':{(1060,812):early}}
        self.assertEqual(gate.apply(check,long),{'first':[1040,4032],'second':[1,0]})


if __name__=='__main__':
    unittest.main()
