"""Controls for the conditional heater-column exclusion."""
from itertools import product
from unittest import TestCase

from joint import wait_column as w


class Budget(TestCase):
    def test_domain_and_cache(self):
        w.bound(1,0,'wait')
        for own,n,m in ((1,False,'wait'),(True,0,'wait'),(-1,1,'wait'),
                        (5797,64,'mixed'),(9,-1,'wait'),(1,1,'other')):
            self.assertRaises(ValueError,w.bound,own,n,m)
        for t in (0,-1,640,True):
            self.assertRaises(ValueError,w.thresholds,[],t)

    def test_closed_endpoints(self):
        for period,price in ((3001,1046),(2470,231),(4096,691),(16384,85),(640,82)):
            before,after = (w.demand(t,'wait') for t in (period-1,period))
            extra = int(period==16384)
            self.assertEqual(after[0]-before[0],price+extra*691)
            self.assertEqual(after[1]-before[1],1+extra)
        for t in (0,3000,3001,110387):
            a,b = (w.demand(t,m) for m in w.MODES)
            self.assertEqual(b[0]-a[0],(2+t//3001)*(1570-1046)+146+231)
            self.assertEqual(b[1]-a[1],1)

    def test_first_fixed_point(self):
        for own,n,mode,t,calls in ((5797,8,'wait',35540,101),(5051,6,'mixed',110387,296),
                                   (63,0,'wait',11104,37),(12945,14,'mixed',212860,563)):
            self.assertEqual(w.bound(own,n,mode),(t,calls))
            self.assertEqual(w.demand(t,mode),(t-own-74*n,calls))
            # Demand is constant between arrivals. Check each earlier segment.
            for period in (3001,2470,4096,16384,640):
                for end in range(period-1,t,period):
                    self.assertGreater(w.demand(end,mode)[0]+own+n*74,end)


class Projection(TestCase):
    def test_shift_endpoint_and_stalls(self):
        # Exhaust the first transfer phase and delays around a ready-by-RETI
        # boundary (566) and around an idle shifter at STS completion (598).
        for initial in range(641):
            for lags in product((0,565,566,567,597,598,599),repeat=2):
                ready,elapsed,unbroken = initial,0,True
                for i,lag in enumerate(lags,1):
                    selection = max(ready,elapsed)+lag
                    stall = selection-ready
                    write,elapsed = selection+42,selection+74
                    ready = max(write,ready+640)
                    self.assertLessEqual(ready-elapsed,566)
                    unbroken &= ready>elapsed
                    if unbroken:
                        self.assertLessEqual(ready-i*74,640+i*566)
                    self.assertEqual(ready<=elapsed,stall>=566)
                    self.assertEqual(ready==write,stall>=598)
        self.assertEqual(42+640-74,608)
        self.assertGreater(42+640-74,566)

    def test_suffix_and_singleton_equality(self):
        # At nine writes at most 5,734 foreground clocks can be hidden
        # without a singleton. 37 suffix calls can cover 37 points, not 38.
        missing = [0]*8+[302,18]
        points = list(range(5734,5773))
        self.assertTrue(w.consecutive(points,5797,9,'wait',missing))
        self.assertFalse(w.consecutive(points[:-1],5797,9,'wait',missing))
        _,calls = w.bound(5797,9,'wait')
        missing[8] = calls+1
        self.assertFalse(w.consecutive(points,5797,9,'wait',missing))
        missing[8] += 1
        self.assertTrue(w.consecutive(points,5797,9,'wait',missing))
        self.assertFalse(w.consecutive(points,5797,9,'mixed',missing))

    def test_first_interval_and_terminal(self):
        points = list(range(1,5798,2))
        a = w.thresholds(points,5797)
        b = w.thresholds([640]+[p for p in points if p>640],5797)
        self.assertEqual(a,b)
        self.assertEqual(a['points'],len(range(641,5797,2)))
        for mode in w.MODES:
            row = a[mode]
            self.assertGreater(row['missed'],row['calls'])
            self.assertLessEqual(row['nextMissed'],w.bound(5797,row['offThrough']+1,mode)[1])
