"""X44. Check slot budgets, handoff and counter limits independently."""
from itertools import product
from unittest import TestCase

from joint import wait_clamp as w


class Clamp(TestCase):
    def test_bounds(self):
        r = w.bounds()
        self.assertEqual(r['counterMax'],[2171,2637,2822])
        self.assertEqual(r['matches'],[-5962,-2961])
        self.assertLess(r['oldB'],r['matches'][1])
        self.assertEqual(r['credit16Max'][-3:],[42015,45016,48017])

    def test_prices(self):
        # Put one A and one B in all possible positions, including
        # omission. The carry at index zero cannot be an old B.
        for gap in (381,392,410):
            r = w.envelope(gap)
            before = latest = reti = tail = 0
            samples = [0,0,0]
            for (_,_,d),same,late in product(w.z.MODES,(0,1),(0,1)):
                slots,probes = w.own(d,same,late)
                n = len(slots)
                self.assertEqual(slots[-1]-slots[-2],1)
                self.assertLess(slots[-1],probes[1])
                for a,b in product(range(-1,n+1),range(0,n+1)):
                    if a==b and b:
                        continue
                    costs = [84]*(n+1)
                    if a>=0:
                        costs[a] = 231
                    if b:
                        costs[b] = 423
                    # Up to, but excluding, the attempted repeated service.
                    for k,place in enumerate(slots,1):
                        before = max(before,place+gap+sum(costs[:k]))
                    lag = gap+sum(costs)
                    latest = max(latest,slots[-1]+lag)
                    for i,t in enumerate(probes):
                        samples[i] = max(samples[i],t+lag)
                    reti = max(reti,probes[-1]+lag+113)
                    tail = max(tail,probes[-1]+113-slots[-1])
            self.assertEqual(before,r['last']-84)
            self.assertLess(before,2321)
            self.assertEqual((latest,reti,tail,samples),(r['last'],r['reti'],r['tail'],r['probes']))
            self.assertLess(reti,2961)
        self.assertEqual(w.envelope(411)['reti'],2961)
        self.assertEqual(w.envelope(390)['last'],2321)
        self.assertLess(w.envelope(390)['last']-84,2321)

    def test_handoff(self):
        for gap in (381,410):
            maxima = [0,0]
            for penult,last,foreground in product((0,84,231),(0,84,231),(0,231)):
                if (penult,last,foreground).count(231)>1:
                    continue
                total = penult+1+last+619+gap
                if foreground:
                    total += foreground+gap
                i = int(231 not in (penult,last))
                maxima[i] = max(maxima[i],total)
                self.assertLess(total,2321)
                self.assertLess(-5376+total+423,-2961)
            self.assertEqual(tuple(maxima),w.handoff(619,gap))

    def test_old_top(self):
        for old,gap,commit in product((0,84,231),(381,410),(160,163)):
            self.assertLess(old+gap+commit+4,1000)
        self.assertLess(113+4,128)

    def test_counter_limits(self):
        # Separate the two deadline branches. A late retry always
        # returns the sampled value plus one, strictly under 3000.
        for level,k in enumerate(w.c.LEVELS):
            for q in range(2667):
                for r in (q,q+1,2999,3000,3001):
                    due = w.c.deadline.retry(k-r,q,level)
                    self.assertEqual(due,max(q+1,r))
                    top = max(w.c.deadline.first(due),2851+128)
                    self.assertEqual(top==3000,r>=3000)
            self.assertGreater(w.c.window(level),3001)
        # Equality at either excluded threshold is sufficient.
        self.assertEqual(w.c.deadline.retry(45017,2999,14),3000)
        self.assertEqual([max(2999,t+128) for t in (2871,2872,2873)],[2999,3000,3001])

    def test_credit(self):
        for level,k in enumerate(w.c.LEVELS):
            for b in range(k):
                self.assertEqual(b<=w.c.window(level),k-b>=3000)
                if b>w.c.window(level):
                    self.assertGreaterEqual(b-3001,0)
        self.assertEqual(w.c.no_edge(16,debt=321)['first'],48018)
        self.assertEqual(w.c.no_edge(16,debt=322)['first'],48017)
