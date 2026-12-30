from itertools import combinations
import unittest

from joint import wait_activebudget as a


class Budgets(unittest.TestCase):
    def test_all_closed_windows(self):
        for size in range(1,7):
            for times in combinations(range(10),size):
                for period in (1,2,4,7):
                    want = max(j-i+1-(y-x)//period for i,x in enumerate(times)
                               for j,y in enumerate(times) if j>=i)
                    got,(x,y,count) = a.carry(times,period)
                    self.assertEqual((got,count-(y-x)//period),(want,want))

    def test_bad_order(self):
        for s in ([],[2,2],[4,3]):
            with self.assertRaises(ValueError):
                a.carry(s,1)

    def test_containment(self):
        rows = {17:[(0,1,25)],21:[(0,0,1)],22:[(2,3,4,9)],23:[],25:[(0,25,30)],
                26:[(11,12,17)]}
        self.assertEqual(a.own(rows,[(12,99)]),{1:13})
        with self.assertRaises(ValueError):
            a.own(rows,[])
        for r in ((0,8,10),(0,23,26),(0,4,4)):
            with self.assertRaises(ValueError):
                a.own(dict(rows)|{23:[r]},[(12,99)])
