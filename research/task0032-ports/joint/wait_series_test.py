"""Enumerate the blocking TX and shifter without the interval formulas."""
from unittest import TestCase

from joint import wait_series as w


class Series(TestCase):
    def test_adjacent(self):
        for x in range(1,75):
            a = w.envelope(x)
            self.assertEqual(a['excluded'],x<=32)
            if x<=32:
                arrival = 154+x-3*640
                for gap in range(1,6):
                    self.assertLess(arrival+gap,-1728)
                    self.assertGreater(arrival+82,-1720)

    def test_all_shifts(self):
        count = 0
        bounds = []
        for a in range(-1728,-1719):
            for gap in range(1,6):
                tx = a-gap-74
                for u in range(tx+42,tx+641):
                    latest = max(u,-1280+5+651)+5+82+5
                    earliest_next = u+640
                    latest_next = max(earliest_next,latest+42)
                    self.assertLess(latest_next,-486)
                    self.assertGreater(earliest_next+640,-486)
                    bounds.append((earliest_next,latest_next,latest))
                    count += 1
        self.assertEqual(count,26955)
        lo,hi,tx = zip(*bounds)
        row = w.envelope(1)
        self.assertEqual([min(lo),max(hi)],row['second'])
        self.assertEqual(max(tx),row['latestTx'])

    def test_sensitivity(self):
        self.assertEqual(w.envelope(1,gap=6)['second'][0]+640,-486)
        self.assertTrue(w.envelope(1,pwm=654)['excluded'])
        self.assertEqual(w.envelope(1,pwm=655)['second'][1],-486)
        self.assertFalse(w.envelope(1,pwm=655)['excluded'])
        self.assertFalse(w.envelope(33)['blocked'])
        self.assertRaises(AssertionError,w.verify,653)
        for x in (-1,0,False,75):
            self.assertRaises(ValueError,w.envelope,x)

    def test_adjacent_phases(self):
        for s in range(-489,-485):
            for x in range(1,33):
                self.assertTrue(w.envelope(x,start=s)['excluded'])
                self.assertTrue(w.credit.bounds(x,-1496,start=s)['credit'])
        for s in (-490,-485):
            self.assertFalse(w.envelope(1,start=s)['excluded'])

    def test_ack_paced(self):
        for x in range(1,75):
            release = 154+x-1280
            self.assertLess(release,-486)
            self.assertGreater(release+640,-486)
            self.assertTrue(w.credit.bounds(x,-1496)['credit'])
