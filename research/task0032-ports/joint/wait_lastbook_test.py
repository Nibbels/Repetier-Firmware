"""Independent Bresenham, cut-mask and Advance controls for the final X suffix."""
from itertools import product
from math import ceil, isqrt
from unittest import TestCase

from joint import wait_lastbook as w


class LastBookings(TestCase):
    def test_from_zero_phase(self):
        for n in range(2,91):
            for e in range(n+1):
                err = 0
                booked = []
                for i in range(n):
                    err -= e
                    booked.append(int(err<0))
                    if err<0:
                        err += n
                self.assertEqual(err,0)
                self.assertEqual(booked[-1],int(e==n))
                self.assertEqual(booked[-2],int(2*e>=n))
                total = 0
                for length,bit in enumerate(reversed(booked),1):
                    total += bit
                    self.assertEqual(total,length*e//n)

    def test_every_line_cut(self):
        # Independent 16-bit mask. An omitted gap is a line change.
        # Accumulate the minimum cost from the occupied clock slots.
        prices = [47338]+[ceil(16000000/isqrt(j*480000)) for j in range(2,17)]
        for d in range(17):
            expected = {}
            for mask in range(1<<d):
                if mask&1 or mask&(mask<<1):
                    continue
                total = sum(prices[j] for j in range(d) if not mask>>j&1)
                cuts = [0]+[j+1 for j in range(d) if mask>>j&1]+[d+1]
                shape = tuple(b-a for a,b in zip(cuts,cuts[1:]))
                expected[shape] = total
            self.assertEqual(sorted(expected),sorted(w.parts(d+1)))
            for shape,total in expected.items():
                for ratio,include in product((3,5),(True,False)):
                    slots = list(shape)
                    slots[-1] -= int(not include)
                    count = sum(len(range(ratio,n+1,ratio)) for n in slots)
                    self.assertEqual(w.suffix(shape,ratio,include),(count,total))

    def test_thresholds(self):
        data = w.bounds()
        self.assertEqual(data['beforeNominal'],7753)
        default = data['profiles'][3]
        self.assertEqual((default['longCases'],default['freshCases']),(1597,2567))
        self.assertEqual(default['byBookings'][5],(135090,17,1))
        self.assertEqual(default['byBookings'][4],(122069,15,1))
        self.assertEqual(data['profiles'][5]['byBookings'][2],(128117,16,0))
        self.assertEqual(w.envelope(3,1684808,11,15)['priorMax'],2)
        self.assertEqual(w.envelope(3,1684808,12)['priorMax'],2)
        self.assertGreater(w.envelope(2,419431,11)['priorMax'],1)
        self.assertGreater(w.envelope(3,w.UNIT,11)['priorMax'],1)
        self.assertGreater(w.envelope(3,1684808,11,16,19586)['priorMax'],1)

    def test_singleton(self):
        # Once the constant lead h is set, a positive singleton in
        # the nominal balance may wait only with no lead and DIR != +.
        for h,d in product(range(3),(-1,0,1)):
            self.assertEqual(w.motion.interval.ss.eligible(1+h,d),h>0 or d==1)
        for q,h in product(range(-34,1),range(3)):
            if q+h<0:
                self.assertLessEqual(q+1,0)
        for t in range(263):
            self.assertGreater(w.CUT-t-6666,824)
        self.assertGreater(47338-19551-19585,824)

    def test_invalid_budget(self):
        for params in ((True,0,11),(3,-1,11),(3,w.UNIT+1,11),(3,0,0),
                       (3,0,11,17),(3,0,11,1,0),(3,0,11,1,47338)):
            with self.assertRaises(ValueError):
                w.envelope(*params)
