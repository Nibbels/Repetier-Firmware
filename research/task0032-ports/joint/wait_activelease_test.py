"""Timer3 wrap, delayed visibility, and independent post-cut service search."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activelease as lease


class ActiveLease(TestCase):
    def test_calendar(self):
        ticks = lease.clock()
        self.assertEqual(ticks,dict(toSample=262,fromSample=2))
        # Sample at zero. Include a match one tick before the clear-flag
        # test to allow late visibility and equality at the final test.
        def reference(past,future):
            return set(k%65536 for k in range(-past-1,future+1)).isdisjoint(range(5,12501))
        for past in (0,262,53034,53035,53036,65536):
            for future in (0,2,4,5,6):
                self.assertEqual(lease.safe(past,future),reference(past,future))
        self.assertFalse(lease.safe(53035,0))
        self.assertFalse(lease.safe(0,5))

    def test_prices(self):
        for name,row in lease.transport(675).items():
            old = 487 if name=='clock' else 483
            total = 84+old+675
            self.assertEqual(row['read'],total+33)
            self.assertEqual(row['timer'],total+1)
            for m,t,expected in ((total,total+1,0),(total,total,10196),(total+2,total+3,
                                    10196 if name=='clock' else 0)):
                slots = tuple(m+k for k in (0,1,2,7,9,11,12,17))
                bad,_ = lease.term.orders(slots,t,0)
                self.assertEqual(bad.bit_count(),expected)
        self.assertEqual(84+487+675+33,1279)

    def test_guards(self):
        for pair in ((0,-1),(-1,4),(1,True),(1.0,4)):
            self.assertRaises(ValueError,lease.safe,*pair)
        self.assertRaises(ValueError,lease.transport,677)
        with patch.object(lease.s.stop,'fits',lambda left:4<=left<=12500):
            self.assertRaises(AssertionError,lease.clock)
