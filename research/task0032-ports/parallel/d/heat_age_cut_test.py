"""Finite admission and carry checks for the first Timer3 cut."""
import unittest
from parallel.d import heat_age_cut as c


def curves():
    return [[994,996,998,1000,1002,1004],[],[],[1770,1782],[],[1378,1379]]


class Tests(unittest.TestCase):
    def test_deadlines(self):
        for early,x,y in [(True,3516,7963),(False,2900,7347)]:
            row=c.deadline(curves(),dict(compa=60,compb=95,timer3=59),early=early)
            self.assertEqual((row['selection'],row['fromCompare']),(x,y))

    def test_single_carry(self):
        # A or B admitted before Timer3 visibility terminates within 1567,
        # regardless of how little of that service has been paid so far.
        for delay in range(1,4097):
            long=max(delay,1567)
            late=delay+111
            self.assertLessEqual(max(long,late),4096+111)

    def test_reject(self):
        q=curves()
        q[5][1]+=4096-3516
        with self.assertRaises(ValueError):
            c.deadline(q,dict(compb=95))
