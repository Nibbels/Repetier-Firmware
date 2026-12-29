"""Independent boundary checks for the handoff from the previous STS UDR0."""
from itertools import product
import unittest

from joint import late_clock as clock


class Clock(unittest.TestCase):
    def test_intermediate_service(self):
        for lower in range(112):
            six,eight,ten = clock.clean(lower)
            self.assertEqual((six,eight,ten),(1440+lower,2399+lower,2937+lower))
            self.assertLess(eight-lower,2470)
        self.assertGreater(clock.clean(111)[1],2470)
        with self.assertRaises(AssertionError):
            clock.clean(132)

    def test_six(self):
        # Even allowing early releases, AT MOST five of six selections
        # can be occupied if a fresh completion is to fall in the TX.
        for a,b,o,r in product(range(2),(0,739,808,850),(0,87),range(7)):
            if a+bool(b)+bool(o)+r!=6:
                continue
            end = 111+27+233*a+b+o+82*r+84
            self.assertLess(end,1+640*r)

    def test_fifteen(self):
        offer = 640-32-1-8-118
        self.assertEqual(offer,481)
        self.assertLessEqual(offer-20,462)
        self.assertGreater(offer-18,462)
        # Measured from the vector entry the STS offset is additional.
        self.assertEqual(offer-34,447)
        self.assertGreater(offer+1,481)


if __name__=='__main__':
    unittest.main()
