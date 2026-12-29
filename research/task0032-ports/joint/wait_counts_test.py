"""Independent checks for the CR16 carry and local starvation bounds."""
from itertools import product
from unittest import TestCase

from joint import wait_counts as w


class Counts(TestCase):
    def test_flag_grid(self):
        # Walk the counter forward instead of extrapolating the last flag.
        overflows,compares = [],[]
        for t in range(-4*16384,0,64):
            counter = (213+t//64)%256
            if not counter:
                overflows.append(t)
            if counter%64==1:
                compares.append(t)
        self.assertIn(-30016,overflows)
        self.assertIn(-21760,compares)
        report = w.bounds()
        for seq,span,key in ((overflows,14473+85,'oFlags'),(compares,4032+1567,'bFlags')):
            live = [t for t in seq if t<-3090 and t+span>-15196]
            self.assertEqual(live,report[key])
        self.assertEqual(w.flags(2752,16384,14820),[-13632])
        self.assertEqual(w.flags(2752,16384,14821),[-30016,-13632])
        self.assertEqual(w.flags(-1280,4096,2468),[-13568,-9472,-5376])
        self.assertEqual(w.flags(-1280,4096,2469),[-17664,-13568,-9472,-5376])

    def test_adc_and_keys(self):
        # All skips and all 32 starting probe counters, even if the ADC
        # was cold. Reconstruct the heater count from all 256 starts.
        for n in range(6):
            seen = set()
            for old,steps in product(range(32),product((0,1),repeat=n)):
                if (old+sum(steps))%32==6:
                    self.assertLess(old+sum(steps),32)
                    seen.add(old)
            self.assertEqual(seen,set(range(6-n,7)))
            for old in range(256):
                if (old+2*n)%256!=12:
                    continue
                prices = []
                for i in range(n):
                    self.assertNotEqual(old,0)
                    old = (old+2)%256
                    prices.append(423 if old&4 else 354)
                self.assertEqual(prices,w.prices(n))
        self.assertEqual(w.prices(4),[423,354,354,423])
        for bad in (-1,6,7,True):
            self.assertRaises(ValueError,w.prices,bad)

    def test_before11(self):
        row = w.before11()
        self.assertEqual(row['match']-row['flag'],3794)
        # Price a complete target body even on a late selection. The
        # prior case moves the cut back by a complete PWM period.
        direct = 111+6+2*231+423+1383+1002+404
        prior = 111+6+4*231+423+1402+690+1910+1008+404-4096
        self.assertEqual(row['fromFlag'],[direct,prior])
        self.assertEqual(row['latest'],-17969)
        self.assertEqual(row['margin'],3)
        self.assertGreater(direct+4,3794)
        self.assertGreater(prior+2*1567-1402-690,3794)

    def test_carry(self):
        # Include the longest possible remainder and both end points.
        self.assertEqual(len(range(-15196-231,-3090+1,2470)),5)
        self.assertEqual(len(range(-15196-245,-3090+1,2470)),6)
        report = w.bounds()
        self.assertEqual(report['calls'],5+4+1+22)
        self.assertEqual(report['ticks'],5*231+2*(354+423)+85+22*82)

    def test_rx(self):
        # Try every possible phase of the first new completion. A full
        # shift register cannot already be receiving the next frame.
        for old in range(4):
            rows = [[0]*old+list(range(t,12107,640))
                    for t in range(608 if old==3 else 0,640)]
            self.assertEqual(max(map(len,rows)),w.received(12106,old))
            self.assertLessEqual(max(map(len,rows))+1,22)
            for n in range(1,11):
                self.assertGreaterEqual(min(r[n-1] for r in rows),w.earliest(n))
        self.assertEqual(w.received(12106,3),21)
        self.assertEqual(w.received(12128,3),22)
        self.assertEqual([w.earliest(n) for n in range(1,7)],[0,0,0,608,1248,1888])

    def test_local_prefixes(self):
        for delta in (0,28,48):
            latest = 0
            for slots in range(10):
                for a,b,o in product(range(2),range(3),range(2)):
                    rx = slots-a-b-o
                    if rx<0:
                        continue
                    own = w.chain.OPEN[slots]-165+delta
                    now = own+231*a+423*b+85*o+82*rx
                    self.assertLess(now,2470)
                    self.assertLess(now,4096)
                    if slots==9:
                        latest = max(latest,now)
                        self.assertLess(now,1888)
            self.assertEqual(latest,w.bounds(delta)['tenth'])
            self.assertTrue(w.bounds(delta)['excluded'])
        self.assertEqual(w.bounds(49)['tenth'],1888)
        self.assertFalse(w.bounds(49)['excluded'])
        for bad in (-1,True,0.5):
            self.assertRaises(ValueError,w.bounds,bad)
