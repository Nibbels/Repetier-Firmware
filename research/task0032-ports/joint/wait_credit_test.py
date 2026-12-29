"""Credit and adjacent-packet exclusions with independent time enumeration."""
from itertools import product
from unittest import TestCase

from joint import wait_credit as w


class Release(TestCase):
    def test_return_range(self):
        self.assertEqual(w.exhaustive(),dict(pairs=14800,latestThird=-1281,
            latestOldest=-2561,latestReady=-1692,lfRange=[-2447,-1734],latestFourth=-1660))
        self.assertFalse(w.bounds(74,-1660)['adjacent'])
        self.assertFalse(w.bounds(1,-1459)['credit'])
        for x in (0,-1,75,1.25,True):
            self.assertRaises(ValueError,w.bounds,x,-1496)

    def test_lf_delay(self):
        for x in range(1,75):
            s = 154+x-640
            d = s-640
            starts = set()
            for wait in range(641):
                # Write while one earlier character can still be shifting.
                selection = d-640-wait-42
                self.assertEqual(selection+42+wait+640,d)
                starts.add(selection)
            row = w.bounds(x,-1460)
            self.assertEqual([min(starts),max(starts)],row['lf'])
            self.assertTrue(all(row['oldest']<t< -1659 for t in starts))

    def test_exhaustive_three_foreground_costs(self):
        gaps = [sum(t) for t in product(range(1,6),repeat=3)]
        for r in w.RETURNS:
            for delay in gaps:
                third = r+delay+82*2
                self.assertLess(third,-1280)
                self.assertLess(third-1280,-2447)
        self.assertLess(-1488+2*82+3*14,-1280)
        self.assertGreaterEqual(-1488+2*82+3*15,-1280)

    def test_adjacent(self):
        for x in range(1,75):
            s = 154+x-640
            # Explicitly test every earlier location of RX3 within N20.
            ends = [s-640*i for i in reversed(range(22))]
            self.assertGreater(ends[-2],-1281)
            for i,t in enumerate(ends):
                if t<=-1281:
                    self.assertLess(ends[i+1]-608,w.RETURNS.start)
            self.assertEqual(ends[-2]-608,w.bounds(x,-1496)['fourth'])
