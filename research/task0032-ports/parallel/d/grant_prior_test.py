"""Adversarial cost, period, clamping and coalescing boundaries."""
from unittest import TestCase
from parallel.d import grant_prior as p


class Prior(TestCase):
    def test_idle(self):
        self.assertEqual(p.check()['margin'],79)
        for period in range(1,3002):
            times = p.foreground(period)
            self.assertLessEqual(times['secondBy'],6619)
            self.assertEqual(times['distinctByPriority'],period>=2588)
        self.assertEqual(p.foreground(3080)['secondBy'],6698)
        self.assertGreaterEqual(p.foreground(first='regular')['secondBy'],6698)

    def test_competing_orders(self):
        times = p.foreground()
        self.assertEqual(times['firstBy'],4011)
        self.assertEqual(times['stickyBy'],5017)
        self.assertEqual(times['clampedBy'],5181)
        # Hold the first handler past the theoretical second flag. Only
        # foreground that finished before entry can survive the overlap.
        for fg in range(4012):
            for elapsed in (397,1200,1999,4000,6010,61000):
                resumed = max(0,6010-fg-elapsed)
                self.assertLessEqual(fg+resumed+1006,6619)
                self.assertLessEqual(fg+164+1006,5181)

    def test_counterexamples(self):
        self.assertFalse(p.foreground(2587)['distinctByPriority'])
        self.assertEqual(p.foreground(first='regular')['secondBy'],6731)
        self.assertRaises(ValueError,p.foreground,0)
        self.assertRaises(ValueError,p.foreground,3001,second_top=3001)
        self.assertRaises(ValueError,p.foreground,first='terminal')

    def test_wire_split(self):
        cost = p.split()
        for t13 in range(7681,7681+809):
            work = 8897+232*(t13>8192)
            self.assertLessEqual(min(t13+640+cost['lastGap'],8320+809),work)
        self.assertGreater(8192+640+66,8897)
        self.assertGreater(810+13*640,8897+232)
        self.assertEqual(p.grant_grid.bound(17,3,regular=1,idle=1,clear=False)['through'],251)
