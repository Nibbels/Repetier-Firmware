"""Forward line schedule and strict selection boundaries for the N64 bridge."""
import unittest
from parallel.d import credit_next as n


def schedule(end58,grants,m,extra):
    # grants are LF54..58. Each release has its own preceding line.
    end=end58
    for lf in grants:
        end=max(end,lf+640)+19*640
    lf59=grants[-1]+m*640+extra+7*640
    return end,max(end,lf59+640)+640


class NextCredit(unittest.TestCase):
    def test_schedules(self):
        for lag in (0,1,640,5000,30000):
            lf=2146+42+7*640+lag
            for old_gap in (0,1,640,40000):
                grants=[lf-i*(7*640+old_gap) for i in range(4,-1,-1)]
                for m in range(60,87):
                    e63,e64=schedule(0,grants,m,0)
                    self.assertLessEqual(e63-lf,54132)
                    self.assertGreaterEqual(e64-e63,n.distance(m))
                    if lag==0 and old_gap==40000:
                        self.assertEqual(e64-e63,n.distance(m))

    def test_third_not_first(self):
        # The third arrival can be byte 1 or byte 2 of N64.
        for old in (1,2):
            for m in range(79,86):
                for x in range(1,85):
                    remaining=[x+i*640 for i in range(old)]
                    first=remaining[-1]+n.distance(m)
                    remaining.extend((first,first+640))
                    self.assertEqual(remaining[2],n.third(old,m)+x-1)
        self.assertEqual(n.first(1,81),3469)
        self.assertEqual(n.third(1,81),4109)
        self.assertEqual(n.third(2,81),4109)
        self.assertEqual(n.first(1,84),5389)

    def test_idle_only_after_wire_bound(self):
        for bound in (4084,3876,3846):
            for m,row in n.table(bound).items():
                extra=row['extra']
                self.assertGreater(n.third(2,m,extra),bound)
                if extra:
                    self.assertEqual(n.third(2,m,extra-1),bound)
        self.assertEqual(n.table(4084)[66]['extra'],9576)
        for args in ((0,81,0),(3,81,0),(1,-1,0),(1,84,-1)):
            with self.assertRaises(ValueError):
                n.third(*args)
