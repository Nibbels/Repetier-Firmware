"""Reverse E at stationary exits, service windows and deliberately weakened bounds."""
from itertools import product
from unittest import TestCase

from joint import wait_end as w


class End(TestCase):
    def test_strict_cut(self):
        for block in (6666,6922):
            for n in range(35):
                t = 19585+n*block
                self.assertEqual(w.due(t,block),n)
                self.assertEqual(w.due(t+1,block),n+1)
        self.assertEqual(w.due(19584,6922),0)

    def test_geometries(self):
        for i in range(36,41):
            row = w.reverse(i,47338,19551)
            self.assertEqual((row['release'],row['penultimate'],row['earlier']),(3,2,0))
            self.assertEqual(row['block'],6666+64*(i-36))
            self.assertGreater(w.due(row['longSuffix'],row['block']),34)
        self.assertEqual(w.reverse(36,47338,47338-19585)['maximum'],4)
        self.assertEqual(w.reverse(36,47338,47338-19586)['maximum'],3)

    def test_boundary_deletions(self):
        # Exhaust short segment partitions. A line boundary can remove
        # only one whole gap, and the next line also has length >= 2.
        for n in range(1,14):
            times = [47338]+[w.end.ceil(16000000,w.speed(k)) for k in range(2,n+1)]
            expected = sum(times[::2])
            totals = []
            for skip in product((False,True),repeat=n):
                if skip[0] or any(a and b for a,b in zip(skip,skip[1:])):
                    continue
                totals.append(sum(t for t,x in zip(times,skip) if not x))
            self.assertEqual(min(totals),expected)

    def test_grid(self):
        self.assertEqual(w.windows(),dict(lag=1884,latestReturn=-35))
        self.assertEqual(w.prices()['thirdBy'],-277)
        self.assertEqual(w.prices(40)['thirdBy'],235)
        self.assertLess(w.prices(40)['secondBy'],-1785)

    def test_late_wait(self):
        # Enumerate retained wait, earlier A already active, or no
        # residual. Allow zero or one extended foreground interruption.
        for i in range(36,41):
            result = w.prices(i,costs=(156,183,231))
            candidates = []
            for start,turn,n in product((604,262,0),(False,True),range(1,4)):
                total = start+1
                if turn:
                    total+=42*64+1359+183+9
                total+=42*64+1359+231+9
                total+=(n-1)*((i+2)*64+1359+231+9)
                candidates.extend((total,total+218))
            self.assertEqual(max(candidates)-17966,result['thirdBy'])
            self.assertLess(result['thirdBy'],0)
        self.assertEqual(w.prices(40,longest=424,costs=(156,183,231))['thirdBy'],0)

    def test_input(self):
        for i in (0,35,41):
            self.assertRaises(ValueError,w.prices,i)
            self.assertRaises(ValueError,w.reverse,i,47338,19551)
        self.assertRaises(ValueError,w.reverse,36,19551,19551)
