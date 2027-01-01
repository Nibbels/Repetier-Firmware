"""Boundary controls for the LF59 hypothesis. None is a measured AVR history."""
import unittest

from . import windows_ack as w
from .windows_tail import compare, ends


class Grant(unittest.TestCase):
    def test_credit_switch(self):
        for x in range(1, 14):
            for shift in (-1, 0, 1, 1040):
                a = w.FIRST_END62 - w.FRAME + shift
                row = w.timing(a, w.FIRST_END62, x, 0)
                self.assertEqual(row['lf'], 64640 - x + max(0, shift))
                self.assertEqual(row['idle'], 7680 - x + max(0, -shift))
                self.assertFalse(row['previousCanFinish'])

    def test_actual_gap_location(self):
        for x in range(1, 14):
            # A delay of the same size *before* N63 does not clear
            # the previous RX which would beat TX1 within this packet.
            gap = 114 + x
            a, b = 52480, 53120
            early = w.timing(a, b + gap, x, 0)
            inside = w.timing(a, b, x, 0, gap)
            self.assertEqual(early['extra'], inside['extra'])
            self.assertEqual(inside['extra'], 7794)
            self.assertFalse(early['previousCanFinish'])
            self.assertTrue(inside['previousCanFinish'])
            self.assertFalse(w.timing(a, b, x, 0, gap - 1)['previousCanFinish'])

    def test_interposed(self):
        for x in range(1, 14):
            self.assertEqual(w.timing(8960, 53120, x, 84)['idle'], -2560 - x)
            # Even a shorter T report of 62 bytes plus busy is too long.
            self.assertEqual(w.timing(8960, 53120, x, 62 + 18)['idle'], -x)
            self.assertEqual(w.timing(8960, 53120, x, 61 + 18)['idle'], 640 - x)
            # Shift E62 only. Arithmetic equality still fails the RX test.
            later = w.timing(8960, 53120 + 2560 + x, x, 84)
            self.assertEqual(later['idle'], 0)
            self.assertFalse(later['previousCanFinish'])
            # New RX gap before byte 17. Simultaneous pure wire equality.
            self.assertEqual(w.timing(8960, 53120, x, 84, 2560 + x)['idle'], 0)

    def test_tx2(self):
        self.assertEqual(w.following(0), 61)
        for n in (1, 7, 18, 62):
            self.assertEqual(w.following(n), 74)
        for n in (63, 64):
            self.assertEqual(w.following(n), 'outsideRing')
        for n in (65, len(w.TEMP), 1000):
            self.assertEqual(w.following(n), 'offWire')
        for x in range(1, 14):
            arrivals = ends(3, x, 640)
            self.assertEqual(compare(arrivals, 1312)[1], 'clear')
            self.assertEqual(compare(arrivals, 1325)[1], 'tie' if x == 13 else 'drop')

    def test_invalid(self):
        for x in (0, 14, True):
            with self.assertRaises(ValueError):
                w.timing(8960, 53120, x, 0)
        for value in (False, -1):
            with self.assertRaises(ValueError):
                w.following(value)
