"""Cross-check the previous Timer1 alternatives and sensitive limits."""
from itertools import product
from unittest import TestCase

from joint import wait_junction as w


class Junction(TestCase):
    def test_summary(self):
        r = w.bounds()
        self.assertEqual(r['cases'],[(15,3),(16,2),(16,3)])
        self.assertEqual(r['directionMargins'],{15:85,16:92})
        self.assertEqual(r['one']['margin'],r['directMin'])
        self.assertEqual(r['several']['margin'],95)
        self.assertFalse(any(r[k] for k in ('runHistory','releaseProof','physicalAcceptance')))

    def test_costs(self):
        total = 0
        for a,b,o in product(range(3),repeat=3):
            serial = 12-a-b-o
            for rx in range(serial+1):
                lag = 381+a*231+b*423+o*111+82*rx+84*(serial-rx)
                total = max(lag,total)
        self.assertEqual(total,2415)
        self.assertLess(840+total+423,4096)
        self.assertGreater(-2961-(1339+total+4+129),-7048+183)

    def test_single(self):
        rows = w.pulse.bounds()
        for name,r in rows.items():
            first = w.earlier_match(r,2415)
            self.assertGreater(first+9472,1217)
            self.assertGreater(first+13632,2063)
            self.assertGreater(first,-6220-1038)
            self.assertGreater(first,-7048+183)
            for tx in range(10+1):
                lag = 163+231+423+tx*84+(10-tx)*82
                f = w.earlier_match(r,lag)
                if name!='wake':
                    self.assertEqual(f,-5962)
                else:
                    fg = -f-1403-1038-2*231
                    self.assertLess(fg,3500)
                    self.assertLess(fg-2*232,2961)
                    self.assertEqual(w.earlier_match(r,lag-163+31),-5962)
        wake = rows['wake']
        self.assertEqual(w.earlier_match(wake,1657-163+35),-5962)
        self.assertEqual(w.earlier_match(wake,1657-163+36),-5963)

    def test_early_slots(self):
        for args in w.pulse.cases():
            _,p,_,_ = w.pulse.own(*args)
            self.assertGreater(p[-6],155)
            self.assertLessEqual(p[-6]-p[0],90)
            self.assertGreater(p[-1],373)
            self.assertLessEqual(max(b-a for a,b in zip(p,p[1:])),600)

    def test_many(self):
        # Vary wait lengths through a whole /64 counter revolution.
        obs = set()
        for n in range(16384):
            t = -5962-n
            for f in (t-3001,t-3002,t-65536):
                for long in (False,True):
                    choice = min(f+381,-6220-888-888-1038-231) if long else f+163
                    d = choice+168
                    flag = d+137+42*64
                    self.assertLessEqual(flag-t,373 if long else 155)
                    first = max(t+423+163,-6220)+168
                    latest = max(first,flag+423+(600 if long else 90)+1)
                    self.assertLess(latest,-5113)
                    obs.add(latest)
        self.assertEqual(max(obs),-5208)

    def test_rest(self):
        for top in range(1050,3000):
            remaining = 3000-top
            for actual in (remaining-1,remaining,61000):
                self.assertGreaterEqual(top+1+actual+1,3001)
        self.assertLess(w.debt.bounds()['credit17Max']+761,6002)
