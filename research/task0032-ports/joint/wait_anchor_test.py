"""Cross-check the backward classification without assuming an entry at 15."""
from itertools import product
from unittest import TestCase

from joint import wait_anchor as w


class Anchor(TestCase):
    def test_pulse_at_x_tail(self):
        # Exhaust the remaining X openings, giving the first
        # three RX and first two TX no additional release floor.
        states = {(0,0,0)}
        for slot in w.c.ret.PLACES[1:]:
            advanced = set(states)
            for b,r,x in states:
                t = 231+slot+423*b+82*r+84*x
                if b==0:
                    advanced.add((1,r,x))
                if r<3 or t>=608+640*(r-3):
                    advanced.add((b,r+1,x))
                if x<2 or t>=231+640*(x-1):
                    advanced.add((b,r,x+1))
            states = advanced
        upper = max(231+207+163+423*b+82*r+84*x for b,r,x in states)
        self.assertEqual(upper,w.immediate()['by'])
        self.assertLess(upper,40+1720)

    def test_top(self):
        # A regular call immediately before the heater match
        # cannot have both a raised TOP and a return before zero.
        for value in range(2872,60001):
            top = max(3000,value+128)
            earliest_reti = 40-top-1+value-4+112
            self.assertGreater(earliest_reti,0)
        self.assertEqual(40-3000-1,-2961)
        self.assertEqual(w.bounds()['previous']['afterReti'],21)

    def test_selection(self):
        r = w.bounds()['target']
        self.assertEqual(r['flags'],list(range(-2496,-1727,64)))
        for flag in range(-2961//64*64,-2559,64):
            for args in w.j.pulse.cases():
                kind,slots,_,_ = w.j.pulse.own(*args)
                if kind in ('ready','wake'):
                    continue
                self.assertGreater(-2961+slots[-1],flag)
                self.assertLess(-2961+423+381+slots[0],-1785)
                for i,(a,b) in enumerate(zip(slots,slots[1:])):
                    peer = 423 if i<=1 else 84
                    self.assertLess(flag+peer+b-a+1,-1785)

    def test_predecessors(self):
        rows = w.bounds()['target']
        for op,phase,ticks in (('D',136,42),('P',184,38)):
            admissible = [t for t in range(-6000,-4000)
                          if any(((t+phase+endpoint)//64+ticks)*64 in rows['flags']
                                 for endpoint in (0,1))]
            lo,hi = rows['prior'][op]
            # Older() keeps the next boundary too.
            self.assertEqual(lo,min(admissible))
            self.assertIn(hi,(max(admissible),max(admissible)+1))
        self.assertEqual(rows['directionBy'],-7048)

    def test_shortest_wait(self):
        rows = list(w.j.pulse.bounds().values())
        for a,b,last in product(rows,repeat=3):
            cutoff = -6220-a['own']-b['own']-last['own']-2*231
            latest = cutoff+a['first']+137+42*64+423+b['gap']+1
            self.assertLess(latest,-5113)
            self.assertLess(-6220-last['own'],-6848)
            self.assertLess(6090-1403-last['own']-462-464,2961)
