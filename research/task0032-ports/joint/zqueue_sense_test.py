"""Independent numeric, induction and exclusion controls for flat CMP."""
from decimal import Decimal, ROUND_HALF_UP
import unittest

from joint import zqueue_sense as z


def exact(sense,reference=0,manual=0):
    fine = reference + 128*(manual+sense)
    return int((Decimal(fine)/100).to_integral_value(rounding=ROUND_HALF_UP))


class Flat(unittest.TestCase):
    def test_rounding(self):
        for s in range(301):
            self.assertEqual(z.target(s),exact(s))
        self.assertEqual(z.interval(180),dict(maxTarget=230,margin=90,pairs=53361))
        self.assertEqual(z.interval(250),dict(maxTarget=320,margin=0,pairs=103041))
        for bad in (-1,301,0.5,True):
            self.assertRaises(ValueError,z.target,bad)
        for bad in (0,251,300,True):
            self.assertRaises(ValueError,z.interval,bad)

    def test_sense(self):
        for cap in range(1,301):
            for current in range(cap+1):
                self.assertEqual(z.increment(current,0,cap),current)
                self.assertEqual(z.increment(current,255,cap),min(cap,current+255))
        self.assertEqual(z.increment(300,1,180),300)
        self.assertEqual(z.increment(240,25,250),250)
        for args in ((0,-1,180),(0,256,180),(301,0,180),(10,1,0),(0,1,301)):
            self.assertRaises(ValueError,z.increment,*args)

    def test_republish(self):
        # Even jumping from either endpoint to every permitted new target
        # while the old correction is outstanding cannot force a wait.
        for s in range(251):
            goal = exact(s)
            for spent in range(321):
                for applied in (spent,320-spent):
                    self.assertLessEqual(abs(goal-applied),320)
                    self.assertFalse(z.delays(goal,applied,True,False))

    def test_exclusions(self):
        for goal in (exact(251),exact(180,manual=71),exact(180,reference=9100)):
            self.assertEqual(goal,321)
            self.assertTrue(z.delays(goal,0,True,False))
            self.assertFalse(z.delays(goal,0,True,True))
        self.assertTrue(z.delays(exact(1),exact(300),True,False))
        self.assertFalse(z.delays(0,exact(300),True,False))
        self.assertTrue(z.delays(0,1,False,False))
        self.assertFalse(z.delays(0,1,False,True))
        self.assertFalse(z.delays(0,0,False,False))


if __name__=='__main__':
    unittest.main()
