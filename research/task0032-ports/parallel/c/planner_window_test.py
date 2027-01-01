"""Both endpoint equalities matter for strict wire-time statements."""
import unittest
from . import planner_window as w


class TestPlannerWindow(unittest.TestCase):
    def test_intervals(self):
        intervals = w.intervals()
        for case, gap, count in (('entryOnly', 383, 14257), ('withPeriod', 1482, 101078)):
            row = intervals[case]
            start, end = row['first'], row['last']
            self.assertEqual(row['starts'], count)
            # Tight counterexample for the arithmetic (not an AVR run).
            # Push all 80 X edges as late as the inequalities allow.
            edges = list(reversed(range(w.EMPTY, w.EMPTY-80*gap, -gap)))
            latest = edges[0]-1
            self.assertEqual(row['latestW'], latest)
            self.assertEqual(start-1+640, latest)
            self.assertEqual(end+1+26*640, w.EMPTY)
            self.assertTrue(start < w.EMPTY-24000 < end)
            self.assertLess(latest, start+640)
            self.assertLess(end+26*640, w.EMPTY)


if __name__ == '__main__':
    unittest.main()
