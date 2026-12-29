"""Independent forward closure and boundary tests for the X44 queue source check."""
from unittest import TestCase

from joint import wait_writers as w


class Writers(TestCase):
    def test_from_retirement(self):
        # Even with no initial successor, refills can reach all 40 counts.
        seen = {((0,0),False)}
        while True:
            new = {(b,dirty or name in ('productive-or-repeat','seamless'))
                   for a,b,name in w.edges() if name!='stationary-exit'
                   for u,dirty in seen if u==a}
            if new<=seen:
                break
            seen |= new
        self.assertEqual(len(seen),121)
        self.assertEqual({u for u,dirty in seen if dirty},{(i,1) for i in range(1,41)})
        self.assertEqual({u for u,dirty in seen if not u[1]},{(i,0) for i in range(41)})
        self.assertEqual(w.suffix((40,0),list(w.edges())),203)

    def test_no_hidden_booking_or_deactivation(self):
        for edge in (((0,0),(1,0),'publish-and-book'),((1,1),(1,0),'lose-active'),
                     ((2,1),(1,0),'seamless'),((0,0),(0,0),'late-lead')):
            self.assertRaises(AssertionError,w.suffix,(0,0),[*w.edges(),edge])

    def test_period_floor(self):
        self.assertEqual(w.SPAN,40-(-17966))
        for root in range(12,1800):
            # Check both sides of each attainable root change.
            for a in ((root*root-1)//2,(root*root+1)//2):
                period = w.first_period(a)
                self.assertEqual(period>w.SPAN,a<=1580641)
                self.assertLess((period-1)**2*(w.isqrt(2*a)**2),32000000**2)
                self.assertGreaterEqual(period**2*(w.isqrt(2*a)**2),32000000**2)
        self.assertEqual(w.first_period(1023999967),1024)
        for value in (True,61,1.5,1023999968):
            self.assertRaises(ValueError,w.first_period,value)

    def test_wait_is_stricter_than_mobile(self):
        self.assertEqual(sum(w.gates().values()),672)
        self.assertTrue(w.sense.delays(-321,0,True,False))
        self.assertFalse(w.sense.delays(-320,0,True,False))
        self.assertFalse(w.sense.delays(0,400,True,False))
        self.assertTrue(w.sense.delays(0,400,False,False))
        # A limit disables movement even for a large residual.
        self.assertFalse(w.sense.delays(-400,0,True,True))
