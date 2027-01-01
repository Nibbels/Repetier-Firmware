"""X44. Check all service orders and strict boundaries separately."""
from itertools import permutations
import unittest

from parallel.d import x_heater as h


class Checks(unittest.TestCase):
    def test_orders(self):
        for slots,b in ((h.x_gap.WIDE,1402),(h.x_gap.REGULAR,1402),(h.x_gap.REGULAR,1567)):
            row = h.window(slots,862,b)
            prices = dict(A=262,B=b,O=85,R=82)
            for i in range(2):
                for order in permutations('ABO'+'R'*i):
                    n = len(order)
                    # Timer1 at any boundary or absent. Before it each
                    # foreground continuation can cost two clocks.
                    for pos in range(n+2):
                        elapsed = sum(prices[v] for v in order)
                        elapsed += 2*n if pos>n else 2*pos+slots[n-pos]
                        self.assertLessEqual(84+501+862+elapsed,row['select'][i])
                        a = order.index('A')
                        # Lower bound on already spent time at A-RETI.
                        spent = sum(prices[v] for v in order[:a+1])
                        self.assertLessEqual(elapsed+2-spent,row['fromAReturn'])

    def test_reentry(self):
        w = h.x_gap.WIDE
        self.assertEqual(h.window(w,862,1402,after=2296)['aMargin'],1)
        with self.assertRaisesRegex(ValueError,'second autonomous'):
            h.window(w,862,1402,after=2295)
        with self.assertRaisesRegex(ValueError,'second autonomous'):
            h.window(w,862,1567)

    def test_next_b(self):
        w = h.x_gap.WIDE
        self.assertEqual(h.window(w,955,1402)['select'][1],4095)
        with self.assertRaisesRegex(ValueError,'second B'):
            h.window(w,956,1402)
        # A longer locked CLI cannot consume any part of the interval
        # between a first post-TX A's return and the next free A.
        self.assertEqual(h.window(w,955,1402)['aMargin'],h.window(w,2,1402)['aMargin'])

    def test_limits(self):
        self.assertEqual(h.window(h.x_gap.WIDE,862,1402)['reti'],[3867,4084])
        self.assertEqual(h.window(h.x_gap.REGULAR,862,1402)['reti'],[3659,3876])
        self.assertEqual(h.window(h.x_gap.REGULAR,862,1567)['reti'],[3824,4041])
        with self.assertRaises(ValueError):
            h.window(h.x_gap.WIDE[:4],862,1402)


if __name__ == '__main__':
    unittest.main()
