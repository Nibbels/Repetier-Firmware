"""X44. Credit conservation and the exact recovery of the waiting cadence."""
from itertools import product
from unittest import TestCase

from joint import wait_cadence as c


class Cadence(TestCase):
    def test_baseline(self):
        r = c.bounds()
        self.assertEqual(r['cases'][15],[(3,2)])
        self.assertEqual(r['cases'][16],[(2,1),(3,1)])
        self.assertEqual(r['noEdge'][16]['first'],48339)
        self.assertEqual(c.no_edge(16,3000)['margin'],2323)
        self.assertEqual(c.no_edge(15,3000)['margin'],5324)

    def test_clamp(self):
        self.assertEqual([p for p in range(61001) if c.last_top(p)==3000],[2840])
        self.assertEqual(min(map(c.last_top,range(61001))),1000)

    def test_split(self):
        for d in (0,1,1000,3000,47338,65535,65536,200000):
            for top in range(65536):
                paid,left = c.split(d,top,False,False)
                self.assertEqual(paid+left,max(d,top)+1)
                self.assertEqual(c.split(d,top,True,True),(0,d+1))

    def test_several_continuations(self):
        # Start at the most negative valid age with a nonnegative
        # lower bound at the primary sample. Repeat some old flags.
        for anchor in (0,1,610,2500,40000,60999):
            for cuts in product(((1000,False),(17000,False),(31000,True)),repeat=3):
                debt = anchor+c.GAP+1
                age = -anchor
                for top,sticky in cuts:
                    if not debt:
                        break
                    paid,debt = c.split(debt-1,top,sticky,sticky)
                    age += paid
                    self.assertGreaterEqual(age+debt,c.GAP+1)
                self.assertGreaterEqual(age+debt+1001,c.no_edge(16)['first'])
        self.assertEqual(c.no_edge(16,debt=322)['first'],48017)
        self.assertEqual(c.no_edge(16,debt=323)['first'],48016)

    def test_last_pulse(self):
        for amount in (322,323,400,4096):
            for delta in range(amount+1):
                a = 1095
                goal = a-amount+delta
                self.assertEqual(goal-a,c.prior_target(amount,delta))
                # Applied value before a positive edge into a is a-1.
                self.assertEqual(goal>a-1,delta==amount)
                self.assertEqual(goal==a,delta==amount)
        self.assertEqual(set(map(c.emitted,range(16))),set(range(128,143)))
        for v in c.NEGATIVE:
            self.assertLessEqual(c.LEVELS[v&15],c.AGE16)

    def test_deadline(self):
        for level in range(16):
            for offset,p in product((-1,0,1),range(2872)):
                age = c.window(level)+offset
                top = max(p+128,c.deadline.first(c.deadline.retry(age,p,level)))
                self.assertEqual(top==3000,offset<=0)
        # Equality at the last clamp restores 3000 even on a shorter request.
        self.assertEqual(max(2872+128,c.deadline.first(c.deadline.retry(45017,1300,14))),3000)

    def test_skip(self):
        self.assertEqual(c.stamp.account(45015,3000,False),48016)
        self.assertEqual(c.stamp.account(45015,3000,True),45015)
        self.assertEqual(c.stamp.account(c.stamp.MAX-10,3000,False),c.stamp.MAX)
        self.assertLess(c.window(14),c.AGE16)
        self.assertLess(c.window(15),c.no_edge(16)['first'])

    def test_reject(self):
        self.assertRaises(ValueError,c.split,47338,3000,False,True)
        self.assertRaises(ValueError,c.split,1,65536,True,True)
        self.assertRaises(ValueError,c.no_edge,14)
        self.assertRaises(ValueError,c.no_edge,15,999)
        self.assertRaises(ValueError,c.last_top,61001)
        self.assertRaises(ValueError,c.prior_target,321,320)
        self.assertRaises(ValueError,c.emitted,16)
