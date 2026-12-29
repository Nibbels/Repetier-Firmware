"""X44 #2995, signed Z carry at THIRD. No linked inputs needed here."""
from random import Random
import unittest

from joint import step_third_z as z
from joint.step_third_test import CAPS, fixture


class ThirdZ(unittest.TestCase):
    def test_signed_phase(self):
        for phase in range(65536):
            # COM on the three upper bytes, NEG on the low byte.
            # SBCI 0xff propagates the carry from a nonzero low byte.
            low = phase & 255
            high = (0xffffff ^ (phase>>8)) + int(not low)
            value = (high<<8 | (-low & 255)) & 0xffffffff
            self.assertEqual(value,(-phase)&0xffffffff)
            for early,limit in ((False,518),(True,639)):
                total = z.required(phase,early_a=early)
                self.assertGreaterEqual(limit,512-(total-phase))
                if total:
                    self.assertLess(limit,512-(total-1-phase))

    def test_saturated(self):
        rng = Random(2995)
        for initial in (z.MAX,-65535,-128,-1,0,1,z.MAX-1):
            saved = expected = initial
            for _ in range(1300):
                top = rng.randrange(65536)
                skip = rng.randrange(2)
                saved = z.account(saved,top,skip)
                expected += (top+1)*(1-skip)
                self.assertEqual(saved,min(expected,z.MAX))
            self.assertEqual(saved,z.MAX)
        self.assertEqual(z.account(-65535,65535,True),-65535)
        self.assertEqual(z.account(-65535,65535,False),1)
        self.assertRaises(AssertionError,z.account,-65536,0,False)

    def test_clear_commit(self):
        for offset in (128,160):
            for phase in range(65536-offset):
                top = phase+offset
                self.assertEqual(z.account(-phase,top,False),offset+1)
        self.assertEqual((z.required(65535),z.required(65535,early_a=True)),(65529,65408))
        # One missed credit can leave an outstanding retry even though
        # the physical distance from the edge is much greater than 512.
        self.assertEqual(z.account(-128,512,True)+639,511)
        self.assertEqual(z.account(-127,512,True)+639,512)

    def test_order(self):
        proof = z.h.s.pwmprice.Proof(z.h.s.pwmprice.timer.Proof(CAPS))
        for tx in (74,84):
            case = fixture(tx)
            for p in z.SITES:
                bad = z.h.requirements(proof,case,(z.h.THIRD,p),{})
                for kind in ('flag','age','long'):
                    self.assertTrue(bad[kind])
                    self.assertTrue(all(x<=tx+175<397 for x,y in bad[kind]))

    def test_sample(self):
        row = z.bounds()
        self.assertEqual((row['sample'],row['withA'],row['upper']),(518,639,2410))
        self.assertEqual((row['age'],row['ageWithA']),(-6,-127))
        self.assertEqual(61+141+190+5,397)
        self.assertLess(518-80+66,512)


if __name__=='__main__':
    unittest.main()
