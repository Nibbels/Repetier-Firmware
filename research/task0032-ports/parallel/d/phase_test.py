"""Brute-force position and strict inequality controls for Timer0 contention."""
from itertools import permutations
from unittest import TestCase

from parallel.d import phase


def brute(base,wrap,b,pwm):
    # Independent placement including non-work-conserving orders.
    # A flag may precede the matching service but never follow its start.
    top = [base,base+84,base+168]
    costs = {'R':84,'B':pwm+2,'O':87}
    for path in ORDERS:
        k,t = 0,base
        for op in path:
            if op=='R':
                top[k] = max(top[k],t)
                k += 1
            if (op=='O' and t<wrap) or (op=='B' and t<b):
                break
            t += costs[op]
    return tuple(top)


ORDERS = tuple(set(permutations('RRRBO')))


class Contention(TestCase):
    def test_orders(self):
        for wrap,b,row in phase.first_e.geometry():
            price = phase.first_e.PWM[row]
            self.assertEqual(brute(963,wrap,b,price),tuple(phase.choices(963,wrap,b,price)))

    def test_edges(self):
        # Equality at first opening allows the competing vector.
        self.assertEqual(tuple(phase.choices(963,5000,964,333)),(963,1382,1466))
        self.assertEqual(tuple(phase.choices(963,5000,963,333)),(1298,1382,1466))
        self.assertEqual(phase.required([1298,1382,1466],1467),52)
        self.assertEqual(phase.required([1298,1382,1466],1466),185)
        self.assertEqual(phase.required([1298,1382,1466],1467,32),20)
        self.assertIsNone(phase.required([1532,1616,1700],1532))

    def test_cost_caps(self):
        self.assertEqual(phase.required([1247,1331,1415],1467),1)
        self.assertEqual(phase.required([1248,1332,1416],1467),2)
        self.assertEqual(phase.clocks(1532),dict(rest0=1464,rest36=1283,
                                                 rest40=1392,zPlusCounter=4466))
        self.assertRaises(ValueError,phase.clocks,1533)

    def test_coverage(self):
        d = phase.check()['rows']
        self.assertEqual(d['warm']['strict'],12132)
        self.assertEqual(d['short']['strict'],12384)
        self.assertEqual(d['hot']['model'],15358)
        for k in ('settled','quietSettled','activeSettled'):
            self.assertEqual(d[k]['strict'],16384)
            self.assertEqual(d[k]['strictFrom'],1)
        self.assertEqual(d['settled']['firstCharge'],1248)
        self.assertEqual(d['quietSettled']['firstCharge'],1164)
