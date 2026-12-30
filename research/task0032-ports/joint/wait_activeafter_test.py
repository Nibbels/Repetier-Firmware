"""Independent order and calendar controls after the first drained RX."""
from itertools import permutations
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activeafter as a


def orders(pending,grid,h,add):
    # Enumerate service words rather than their multiplicities. Allow the
    # whole excess in the first interval, then only h per next interval.
    # This dominates any allocation with the same bound on every prefix.
    worst = [0]*3
    end = 0
    for clocks in ('B','O','BO'):
        cost = dict(T=149,B=654 if grid and clocks=='BO' else 740,O=85,R=82)
        for word in set(permutations(clocks+'T'*pending+'RRR')):
            now = 84+h+add
            n = 0
            for event in word:
                if event=='R':
                    if now+33 >= (n+2)*640:
                        return None
                    worst[n] = max(worst[n],now+33)
                    n += 1
                now += cost[event]+h
            if now>=1920:
                return None
            end = max(end,now)
    return worst,end


class After(TestCase):
    def test_orders(self):
        rows = a.check()['rows']
        for key,(h,x) in {'grid/pending':(68,254),'grid/off':(141,408),
                          'separate/pending':(47,168),'separate/off':(112,322)}.items():
            row = rows[key]
            self.assertEqual((row['each'],row['extra']),(h,x))
            t = key.endswith('pending')
            grid = key.startswith('grid')
            for n,m,name in ((h,0,'uniform'),(5,x,'burst')):
                result = row[name]
                self.assertEqual(orders(t,grid,n,m),(result['reads'],result['end']))
                self.assertIsNone(orders(t,grid,n+(m==0),m+(m!=0)))

    def test_calendar(self):
        # Start with overflow at zero. Relative to it, walk forward
        # through two full OCR cycles and four B classes per cycle.
        events = [(64+4096*i,i%4) for i in range(8)]
        distances = [min(abs(t-o) for t,g in events if g==k
                         for o in (0,16384,32768)) for k in range(4)]
        self.assertEqual(distances,[64,4160,8128,4032])
        self.assertEqual(a.geometry(),739)
        self.assertIsNotNone(a.window(False,739,141,0,4031-1915))
        self.assertIsNone(a.window(False,739,141,0,4032-1915))
        self.assertIsNone(a.window(False,825,112,0,4096-1827))

    def test_guards(self):
        for args in ((1,739,68,0,0),(False,738,1,1,1),(True,825,0,0,0),
                     (False,739,5,0,-1),(True,825,5,1.0,0)):
            self.assertRaises(ValueError,a.window,*args)
        with patch.object(a.term,'TICKS',175):
            self.assertRaises(AssertionError,a.handoff)
        with patch.object(a.term,'O',87):
            self.assertRaises(AssertionError,a.handoff)

    def test_local_prefixes(self):
        for n in range(1,8):
            for i in range(n):
                for charge in (36,119):
                    path = [5]*n
                    path[i] = charge
                    self.assertLessEqual(sum(path),5*n+114)
        self.assertEqual(orders(True,False,5,114),([1225,1312,1399],1453))
        self.assertIsNone(a.window(True,825,119,0,943))
