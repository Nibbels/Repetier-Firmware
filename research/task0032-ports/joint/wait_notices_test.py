from unittest import TestCase

from joint import wait_notices as w


class Clock(TestCase):
    def test_fraction(self):
        # Independent step-by-step recurrence for all initial residues.
        elapsed = [0]*125
        residue = list(range(125))
        for services in range(1,1955):
            for i,r in enumerate(residue):
                elapsed[i] += 1+(r>=122)
                residue[i] = (r+3)%125
            self.assertEqual(w.ms_upper((services-1)*16384),max(elapsed))

    def test_thresholds(self):
        for name,threshold,first,cycles in (('partialTimeout',201,196,3178496),
                                            ('wait',1001,977,15974400),
                                            ('busy',2000,1953,31965184)):
            self.assertEqual(w.limits()[name],dict(threshold=threshold,
                                                    firstPossibleServices=first,safeCycles=cycles))
            self.assertLess(w.ms_upper(cycles),threshold)
            self.assertGreaterEqual(w.ms_upper(cycles+1),threshold)
            # Original remainder at which the additional service can be decisive.
            self.assertTrue(any((r+128*first)//125>=threshold for r in range(125)))

    def test_invalid(self):
        for v in (False,1.0,-1,None):
            self.assertRaises(ValueError,w.ms_upper,v)


class Wire(TestCase):
    @staticmethod
    def ticks():
        rx = {n:10000+(n-14)*14080 for n in range(15,270)}
        ack = {n:t+5000 for n,t in rx.items()}
        return rx,ack

    def test_first_and_lookback(self):
        rx,ack = self.ticks()
        result = w.wire_bounds(0,rx,ack)
        self.assertEqual(result['adjacent'],dict(first=15,last=16,cycles=43160,
                                                 msUpper=w.ms_upper(43160)))
        self.assertEqual(result['five'],dict(first=15,last=20,cycles=75400,
                                             msUpper=w.ms_upper(75400)))
        self.assertTrue(result['oneBusy'] and result['noWait'] and result['noPartialTimeout'])

    def test_all_windows(self):
        # Move one larger gap through the full range, including the last ACK.
        for n in range(16,270):
            rx,ack = self.ticks()
            for k in range(n,270):
                rx[k] += 20000
                ack[k] += 20000
            result = w.wire_bounds(10000,rx,ack)
            self.assertEqual(result['adjacent']['cycles'],2*14080+5000+20000)
            self.assertEqual(result['five']['cycles'],5*14080+5000+20000)
            self.assertEqual(result['adjacent']['first'],n-1)
            self.assertEqual(result['five']['first'],max(15,n-5))

    def test_exact_bounds(self):
        for key,start,limit in (('noPartialTimeout',267,3178496),
                                ('noWait',267,15974400),('oneBusy',264,31965184)):
            rx,ack = self.ticks()
            for delta in (0,1):
                ack[269] = rx[start]+limit+delta
                result = w.wire_bounds(10000,rx,ack)
                self.assertEqual(result[key],delta==0)
                self.assertEqual(result['adjacent']['last'],269)
                self.assertEqual(result['five']['last'],269)

    def test_distinct_requirements(self):
        # Long silence near M110 only affects the conservative wait check.
        rx,ack = self.ticks()
        for d in (rx,ack):
            for n in d:
                d[n] += 16000000
        result = w.wire_bounds(0,rx,ack)
        self.assertFalse(result['noWait'])
        self.assertTrue(result['oneBusy'])
        # Five equal gaps can exceed the busy limit even if two fit the wait budget.
        rx = {n:(n-14)*6500000 for n in range(15,270)}
        ack = {n:t+5000 for n,t in rx.items()}
        result = w.wire_bounds(0,rx,ack)
        self.assertTrue(result['noWait'])
        self.assertFalse(result['oneBusy'])

    def test_invalid(self):
        rx,ack = self.ticks()
        for t in (rx[15],True,1.5,-1):
            self.assertRaises(ValueError,w.wire_bounds,t,rx,ack)
        for group in (rx,ack):
            for value in (True,0.5,-1,group[17],group[19]):
                with self.subTest(value=value):
                    old = group[18]
                    group[18] = value
                    self.assertRaises(ValueError,w.wire_bounds,0,rx,ack)
                    group[18] = old
        for r,a in (({},ack),(rx,{}),(rx,rx),(ack,rx)):
            self.assertRaises(ValueError,w.wire_bounds,0,r,a)
