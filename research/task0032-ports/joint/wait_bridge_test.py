"""Independent boundary checks for the two waiting interrupts around -2961."""
from itertools import product
from unittest import TestCase

from joint import wait_bridge as w


class Bridge(TestCase):
    def test_outside_b(self):
        flag = -5376
        # Try any penultimate instant up to the latest slot and both
        # orderings on the flag edge. Keep only paths not selecting B.
        for tie in (0,1):
            paths = {(t,None) for t in range(-5962+429,-3594)}
            for step in (1,608):
                after = set()
                for t,reti in paths:
                    if t<flag+tie:
                        for work in (0,74,82):
                            after.add((t+work+step,reti))
                    if reti is None:
                        after.add((t+231+step,t+231))
                    else:
                        self.assertLess(t-reti,2321)
                paths = after
            latest = []
            for t,reti in paths:
                self.assertGreater(t,flag)
                first = t+163
                if reti is None:
                    # Even an A winning here cannot repeat.
                    reti = first+231
                    first = reti+163
                self.assertLess(first-reti,2321)
                latest.append(first+691)
            # Accounting for the exact slot crossing sharpens the proof.
            self.assertEqual(max(latest),-3439+tie)
            self.assertLessEqual(max(latest),w.bounds()['outsideB'])

    def test_later_b(self):
        b = w.bounds()
        self.assertEqual(b['insideB'],-5962+2976-608)
        self.assertLess(b['oldB'],-2961)
        self.assertGreater(-5962+2976+163+691,-2961)
        self.assertEqual(b['nextB'],(192+1-213)*64)
        self.assertEqual(b['nextO'],(256-213)*64)

    def test_selection(self):
        b = w.bounds()
        self.assertEqual(b['previousTimer1'],40-6002+2976)
        self.assertLess(b['previousTimer1'],40-3001)
        for t in range(-1785,-1719):
            self.assertLessEqual(t-2321,b['previousA'])
        self.assertLess(b['previousA'],40-3001)
        late = [40-3001+carry+gap for cost in (0,74,82)
                for carry in range(cost+1) for gap in range(6)]
        self.assertEqual((min(late),max(late)),b['selection'])
        self.assertGreater(40-3001+84+5,b['selection'][1])

    def test_slot_prices(self):
        b = w.bounds()
        for d,last,n in ((0,432,10),(2,434,11)):
            self.assertEqual(w.z.slots(d)[-1],last)
            totals = []
            for a,r in product(range(2),range(n+1)):
                for tx in range(n-a-r+1):
                    work = a*231+r*82+tx*74
                    totals.append(-2874+last+work)
            self.assertLessEqual(max(totals),b['last'])
            self.assertLess(max(totals),b['nextB'])
            self.assertLess(max(totals)+608,40)
            self.assertLessEqual(928+d+87+max(totals)+2874-last,2872)
        self.assertEqual(max(totals)+608,b['reti'])

    def test_suffix(self):
        b = w.bounds()
        trials = []
        for a,pwm in product(range(2),repeat=2):
            for tx in range(12-a-pwm):
                rx = 11-a-pwm-tx
                trials.append(163+82+231*a+691*pwm+82*rx+74*tx)
        self.assertEqual(max(trials),b['coarse'])
        self.assertEqual(-2961+1042+max(trials),b['coarseReti'])
        self.assertLess(b['coarseReti'],0)
        self.assertLessEqual(max(trials)+930+128,3000)
        by_length = dict(zip(w.SUFFIXES,w.GAPS))
        self.assertGreater(by_length[3500-1040],w.SHORT_GAP)
        self.assertEqual(by_length[3500-1040-231],w.SHORT_GAP)
        self.assertEqual(by_length[2961-1040],w.SHORT_GAP)

    def test_credit(self):
        self.assertEqual(w.z.CREDITS[-1]+3001,w.CREDIT)
        self.assertEqual(w.CREDIT+3001,51017)
        for sample in range(2873):
            self.assertLess(w.CREDIT+sample,51017)
            self.assertLessEqual(sample+128,3000)
