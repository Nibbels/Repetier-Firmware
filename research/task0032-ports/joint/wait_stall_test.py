from itertools import accumulate,product
import unittest

from joint import wait_stall as w


class Stall(unittest.TestCase):
    def test_intervals_against_complete_enumeration(self):
        for gaps in product((1,5),repeat=6):
            pts = list(accumulate(gaps))
            table = w.spans(pts[:-1],pts[-1],services=4,runs=3)
            # Each adjacent pair of selected gaps costs one stolen
            # opportunity unless a fresh run begins there.
            for k,m in product(range(4),range(5)):
                expected = 0
                for selected in product((0,1),repeat=len(gaps)):
                    runs = sum(x>y for x,y in zip(selected,(0,)+selected))
                    if runs<=k and sum(selected)<=m+k:
                        expected = max(expected,sum(x*y for x,y in zip(gaps,selected)))
                self.assertEqual(table[k][m],expected)

    def test_adjacent_runs_and_rejections(self):
        row = w.spans([4,8],9,services=1,runs=2)
        self.assertEqual(row,[[0,0],[4,8],[8,9]])
        for pts,end,m,k in (([0],3,0,1),([3],3,0,1),([1,1],3,1,1),
                            ([],5,39,1),([1],2,0,8),([False],2,1,1)):
            with self.assertRaises(ValueError):
                w.spans(pts,end,m,k)

    def test_nested_charge(self):
        # The same interrupt may not occupy both an outer and a nested gap.
        f = w.spans([6,12,18],20)
        p = w.spans([8,16],20)
        self.assertEqual(w.joined(f,p,1,0,(1,1,100),1),74+100+12+16)
        self.assertEqual(w.joined(f,None,1,0,(1,1,100),1),74+100+18+1716)
        self.assertEqual(w.joined(f,p,0,0,(1,1,100),7),4480)
        for k,m in ((2,0),(1,38),(1,-1)):
            with self.assertRaises(ValueError):
                w.joined(f,p,k,0,(1,m,100),1)

    def test_original_failure(self):
        broad = w.old.bound(12106,(1716,1570,1405),(231,)*3,214)
        self.assertEqual(broad['margin'],-31)
        self.assertEqual(w.old.w.received(608,3),4)
        self.assertEqual(w.old.w.received(607,3),3)
