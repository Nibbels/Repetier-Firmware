"""Timer1 CTC return with either endpoint of the low-byte read."""
from itertools import accumulate
from unittest import TestCase

from joint import wait_return as w


class Return(TestCase):
    def test_positions(self):
        # POP, RET, LDI, MOVW, CALL, PUSH, MOVW, LDD/ANDI/STD, CPSE,
        # RJMP, CALL. End at the CLI of retireFront.
        self.assertEqual(list(accumulate([2,2,2,5,1,1,5,2,2,1,2,1,2,1,2,5],initial=0)),
                         list(w.PLACES))
        self.assertEqual(len(w.PLACES),17)

    def test_timer(self):
        t = w.clock()
        for phase in range(60001):
            for age in (0,1,2):
                sample = phase+age
                compare = max(1000,sample+160)+1
                self.assertLessEqual(compare-phase,max(1001-phase,t['untilCompare']))
                self.assertLess(sample+115,compare)
        self.assertEqual(t['untilCompare'],163)
        self.assertEqual(max(1000,2840+t['clamp']),3000)

    def test_wrap(self):
        self.assertLess(60000+160,61000)
        self.assertEqual(60840+160,61000)
        self.assertGreater(65376,61000)
        self.assertEqual((65376+160)&65535,0)
