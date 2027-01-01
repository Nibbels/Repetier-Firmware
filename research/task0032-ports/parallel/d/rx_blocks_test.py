from itertools import product
import unittest
from parallel.d import rx_blocks as r,rx_early_test


class BlockTests(unittest.TestCase):
    def setUp(self):
        fixture=rx_early_test.EarlyRxTests()
        fixture.setUp()
        self.row=fixture.rows['single15NoTov3']

    def test_alignment(self):
        self.assertEqual(r.price(self.row),dict(paid=327,rest=665,offset=129,finish=14387))
        for kw in [dict(offset=128),dict(peak=993),dict(selection=3835),
                   dict(offset=1997),dict(ack=16297)]:
            with self.assertRaises(ValueError):
                r.price(self.row,**kw)

    def test_publish(self):
        self.assertEqual(r.groups(2),[0,1,2])
        self.assertEqual(r.groups(3),[0,1,2,4])
        with self.assertRaises(ValueError):
            r.groups(3,threshold=11)
        # Recount by explicit sample indices, without the state recurrence.
        for n in (2,3):
            seen=set()
            for word in product((0,1),repeat=4*n):
                samples=[i//4 for i,yes in enumerate(word) if yes]
                for i in range(32):
                    seen.add(sum(1<<j for j in samples[31-i::32]))
            self.assertEqual(sorted(seen),r.groups(n))

    def test_phases(self):
        for phase in range(r.T):
            first=(129-phase)%r.T
            for n in (2,3):
                for bad in range(n):
                    ends=[first+r.T*j+self.row['reti'] for j in range(n) if j!=bad]
                    self.assertLess(ends[-1],n*r.T+14387)
                    self.assertEqual(len(ends),n-1)
        with self.assertRaises(ValueError):
            r.derive(b'{}')
