"""Boundary controls for RX count, first deviation and credited fourth start."""
import unittest

from . import windows_tail as w
from joint import solo_restart_gate


class Tail(unittest.TestCase):
    def test_least_selection(self):
        for work in (1, 672, 6304 + 672, 6698 + 672, 12945 + 672):
            for contiguous in (False, True):
                s, limit = w.horizon(work, contiguous)
                rx, b = 0, 0
                for t in range(1, s + 1):
                    self.assertEqual(t - rx - b >= work, t == s)
                    if contiguous and t % 640 == 0:
                        rx += 66
                    if t % 4096 == 0:
                        b += 232
                if contiguous:
                    self.assertLessEqual(solo_restart_gate.required(limit), work)
                    self.assertGreater(solo_restart_gate.required(limit + 1), work)

    def test_bursts(self):
        row = w.bursts(9971)
        self.assertEqual(row['polls'][58], [(83, 43149), (102, 55309), (121, 67469)])
        self.assertEqual(row['afterWait'], {'ack': (86, 45069), 'gap': (98, 52749)})
        self.assertEqual(w.horizon(7370, False), (7602, 8881))

    def test_crossing(self):
        self.assertEqual(w.ends(3, 1), [1, 641, 1281])
        self.assertEqual(w.ends(3, 1, 640), [1, 641, 1281, 1921])
        self.assertEqual(w.ends(2, 1, 640), [1, 641, 1920, 2560])
        self.assertEqual(w.compare(w.ends(3, 1), 1325), (False, 'clear'))
        self.assertEqual(w.compare(w.ends(3, 13, 640), 1325), (False, 'tie'))
        self.assertEqual(w.compare(w.ends(3, 1, 654), 1325), (False, 'clear'))
        self.assertEqual(w.compare(w.ends(3, 1, 640, 0), 1325), (False, 'drop'))
        self.assertEqual(w.compare(w.ends(2, 1, 640, 0), 1325), (False, 'drop'))

    def test_priority(self):
        self.assertEqual(w.prefixes()['minIdleForX1'], [99, 115])
        for p in range(672, 696):
            for x in range(1, 85):
                required = w.preceding(p, x, 82)
                self.assertEqual(p + x - 640 - required, -82)
                self.assertGreater(p + x - 640 - (required - 1) + 82, 0)
        # Input with an extra earlier RX follows a different timer prefix.
        with self.assertRaises(ValueError):
            w.preceding(754, 74, 82)

    def test_ack_distance(self):
        # If both ACKs touch, a 7-byte M105 can still occupy this RX slot.
        self.assertLess(w.gap_before_ack(7, 3, 7, 1), 0)
        self.assertEqual(w.gap_before_ack(19, 3, 7, 1), 7679)
        self.assertEqual(w.gap_before_ack(19, 3, 8, 1), 7039)
