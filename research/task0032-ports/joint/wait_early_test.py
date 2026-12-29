"""Enumerate the two interrupt choices independently for the heater window."""
from unittest import TestCase

from joint import wait_early as w


def timeline(m,a,price,delay):
    elapsed = m
    r = 0
    picks = []
    while r<3:
        if a<=elapsed:
            elapsed += price
            a = 1<<30
        else:
            picks.append(elapsed)
            if elapsed+33>=(r+2)*640+delay:
                return None
            elapsed += 82
            r += 1
            if elapsed<r*640+delay:
                return picks
        elapsed += 2
    raise AssertionError('No RX gap')


class Early(TestCase):
    def test_orders(self):
        for key,row in w.compare().items():
            tx,z,service = key.split('-')
            m = int(tx)+w.Z[z]+392
            a = row['firstA']
            price = w.COST.get(service,231)
            shift = row['third']-1280
            choices = {tuple(timeline(m,t,price,shift)) for t in range(a,1533)}
            self.assertEqual(choices,set(map(tuple,row['orders'])))
            self.assertEqual(max(max(seq) for seq in choices)+1,row['timer'])
            if shift:
                self.assertIsNone(timeline(m,a,price,shift-1))

    def test_phase_count(self):
        for floor,n in ((1532,10196),(1179,11608),(1414,10668),(1496,10340)):
            self.assertEqual(w.phase_count(floor),n)
            self.assertEqual(w.phase_count(floor-1),n+4)
        self.assertRaises(AssertionError,w.phase_count,1533)

    def test_no_step_credit(self):
        self.assertIsNone(timeline(1087,1,231,0))
        self.assertEqual(timeline(1087,1,156,0),[1245,1329,1413])
        self.assertEqual(timeline(1094,1,145,0),[1241,1325,1409])
        self.assertIsNone(timeline(1094,1094,231,0))
        self.assertEqual(timeline(1094,1095,231,0),[1094,1411,1495])

    def test_inputs(self):
        for args in ((80,611,156,'early'),(84,610,156,'early'),(84,611,155,'early')):
            self.assertRaises(AssertionError,w.line,*args)
        self.assertRaises(ValueError,w.line,84,611,156,'other')
