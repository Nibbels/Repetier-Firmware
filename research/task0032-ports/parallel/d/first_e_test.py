"""Independent prefix and phase checks for the direct admission bound."""
from itertools import permutations
from unittest import TestCase

from parallel.d import first_e as f


class Direct(TestCase):
    def test_flag_grid(self):
        # Reconstruct the next equality starting at row 0, scrolling
        # through all four PWM slots instead of classifying by quotient.
        for wrap, b, row in f.geometry():
            k = 0
            next_flag = wrap+64
            while next_flag > 4096:
                next_flag -= 4096
                k -= 1
            self.assertEqual((next_flag, k % 4), (b, row))
            self.assertTrue(1 <= b <= 4096)
            if b <= 1920 and row:
                self.assertGreater(wrap, 1920)

    def test_prefixes(self):
        # Drop lower bounds on arrivals. The pair B/O can appear
        # together only for PWM row 0. Enumerate all service orders.
        for slots in (f.DIRECT, f.LIMIT):
            for tx in (61, 74, 78, 84):
                for a in (0, 145, 168, 183, 186, 231):
                    results = [0]*3
                    for row, b in enumerate(f.PWM):
                        for order in set(permutations('RRRB'+('O' if not row else '')+('A' if a else ''))):
                            cost = dict(A=a, B=b, R=f.RX, O=f.OVF)
                            t, j = tx, 0
                            for slot, op in zip(slots, order):
                                if op == 'R':
                                    results[j] = max(results[j], t+slot+f.READ)
                                    j += 1
                                t += cost[op]
                            self.assertEqual(j, 3)
                    bound = f.window(slots, a, tx)
                    self.assertEqual(bound['reads'], results)
                    self.assertEqual(bound['last'], results[-1]+49)

    def test_counterexamples(self):
        self.assertEqual(f.window(f.DIRECT, 145)['strictFrom'], 1)
        self.assertEqual(f.window(f.DIRECT, 168)['strictFrom'], 16)
        self.assertEqual(f.window(f.LIMIT, 145)['strictFrom'], 54)
        self.assertGreater(f.window(f.LIMIT, 231)['strictFrom'], 84)
        with self.assertRaises(ValueError):
            f.window(f.DIRECT[:3], 145)
        with self.assertRaises(ValueError):
            f.window(f.DIRECT, 290)
        with self.assertRaises(ValueError):
            f.window(f.DIRECT, 145, 85)
