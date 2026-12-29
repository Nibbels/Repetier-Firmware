"""Necessity of five starts for the prepared grant, before looking at ACK age."""
from itertools import product
from unittest import TestCase
from joint import wait_shifts as s


class Shifts(TestCase):
    def test_arrival(self):
        row = s.check()
        self.assertEqual((row['phases'],row['starts'],row['follow']), (128,5,3))
        self.assertEqual(sum(row['credit'].values()),2816)
        self.assertFalse(row['runHistory'] or row['physicalAcceptance'] or row['releaseProof'])

    def test_serial_budget(self):
        t = s.timer()
        for n in range(10):
            for m in range(10-n):
                elapsed = 267+n*82+m*74
                if n>4+elapsed//640 or m>2+elapsed//640:
                    continue
                self.assertLessEqual(-2874+432+n*82+m*74,t['last'])
                self.assertLess(t['last'],-1785)

    def test_slot_bounds(self):
        for lag,rx,tx in product(range(88),range(4),range(4)):
            ret = -2961+1040+lag+rx*82+tx*74
            if ret>=-1720:
                continue
            if tx:
                self.assertLessEqual(rx,1)
                self.assertLess(-2961+lag+166+rx*82+42,-2560)
            if ret<-1808:
                self.assertLess(rx,2)
                self.assertGreater(-2961+lag+431,-2560)

    def test_credit(self):
        for start,x in product(s.S,s.X):
            r = s.forced(start,x)
            shifts = r['first'],r['second'],r['third']
            for j in range(22):
                lf = start+x-(j+2)*640
                reason = s.paced(j,start,x)
                if reason=='spacing':
                    self.assertTrue(any(0<abs(lf-z)<640 for z in shifts))
                elif reason=='predecessor':
                    self.assertTrue(lf<=-2560 and lf+1280>shifts[0])
                else:
                    self.assertLessEqual(lf,-3200)

    def test_b_margin(self):
        self.assertTrue(s.forced(-489,1,bmax=482)['excludedIdle'])
        self.assertFalse(s.forced(-489,1,bmax=483)['excludedIdle'])
        self.assertFalse(s.forced(-486,32,bmax=651)['excludedIdle'])

    def test_domain(self):
        for args in ((-490,1),(-485,1),(-486,0),(-486,33),(-486,True)):
            with self.assertRaises(ValueError):
                s.forced(*args)
        for j in (-1,22):
            with self.assertRaises(ValueError):
                s.paced(j,-486,1)
