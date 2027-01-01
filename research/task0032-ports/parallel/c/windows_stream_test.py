"""Counterexamples at a hold, a broken TX train, and proof boundaries."""
import unittest

from . import windows_stream as w


class Stream(unittest.TestCase):
    def test_profile(self):
        row = w.check()
        self.assertEqual(row['ordinary'], dict(inside=3762, startup=1, firstWindowAdjacent=4,
                                               adjacentOrAfterLF=213, excludedByPrefix=3979))
        self.assertEqual(row['hold58']['extraHold'], 1)
        self.assertEqual(w.coverage([58, 109, 160, 211])['excludedByPrefix'], 3975)

    def test_reconstruct(self):
        # Forward schedule from LF ending at zero. Delay only the
        # first subsequent TX start. Choose S so H=t-640 ends at S-x.
        for width in (61, 74, 84):
            for idle in (0, 1, 84, 639, 640, 703):
                for count in (1, 2, 5, 65):
                    h = count * 640 + idle
                    for x in range(0, 640):
                        start = h + x
                        self.assertEqual(w.phase(start-640, idle, width),
                                         (x, count) if 1 <= x <= width else None)

    def test_whole_frame_delay(self):
        for k in (0, 1, 2, 49_999):
            self.assertIsNone(w.phase(k*640))
            self.assertEqual(w.phase(k*640+1), (1, k+1))
            self.assertEqual(w.phase(k*640+84), (84, k+1))
            self.assertIsNone(w.phase(k*640+85))
        self.assertEqual(w.phase(640, 639), (1, 1))
        self.assertIsNone(w.phase(0, 639))
        self.assertIsNone(w.phase(1, 640))

    def test_invalid(self):
        for args in ((True,), (-1,), (1, -1), (1, 0, 0), (1, 0, 640)):
            with self.assertRaises(ValueError):
                w.phase(*args)
        with self.assertRaises(ValueError):
            w.coverage([19])
