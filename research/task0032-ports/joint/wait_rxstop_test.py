import unittest
from joint import wait_rxstop as stop


class Stop(unittest.TestCase):
    def test_feature_boundaries(self):
        self.assertEqual(stop.bound(45,13),58)
        self.assertEqual(stop.bound(45,150),195)
        self.assertRaises(ValueError,stop.bound,45,151)
        self.assertEqual(stop.bound(196,194),390)
        self.assertRaises(ValueError,stop.bound,196,195)

    def test_invalid_counts(self):
        for state,n in ((-1,4),(391,0),(45,-1),(45,True),(1.0,12)):
            self.assertRaises(ValueError,stop.bound,state,n)

    def test_changed_cut(self):
        raw = bytearray(8704)
        raw[stop.tick.COUNT] = 45
        with self.assertRaisesRegex(ValueError,'Different state'):
            stop.snapshot(raw)
        for i in (stop.FEATURE,stop.tick.TICK,stop.tick.COUNT,stop.tick.COUNT+1):
            changed = raw.copy()
            changed[i] ^= 1
            with self.assertRaisesRegex(ValueError,'pending tick'):
                stop.snapshot(changed)

    def test_late_candidates(self):
        from joint import wait_rxpoll as poll
        for i in range(64):
            calls = poll.BASE-25460+len(poll.calendar(i)['b'])
            self.assertLessEqual(stop.bound(45,calls),58)
        self.assertEqual(calls,13)
