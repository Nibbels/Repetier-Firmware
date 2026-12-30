"""Independent counter, cadence and interrupt-order checks for the two direct cuts."""
from unittest import TestCase
from unittest.mock import patch

import networkx as nx

from joint import wait_activereturn as a
from joint.wait_settings_test import brute


class ActiveReturn(TestCase):
    def test_signed_cadence(self):
        for p in [-(1<<31),-17,*range(-16,0),*range(1,18),(1<<31)-1]:
            for state in range(256):
                observed = []
                for elapsed in (0,1,102033,102034,(1<<24)-1):
                    current = state%16
                    if (state//128)!=(p<0) or elapsed>=102034:
                        current = 15
                    observed.append(max(current,16-abs(p)))
                self.assertEqual(a.level_floor(p,state),min(observed))
        self.assertEqual([a.level_floor(p,0) for p in (1,15,16,-16)],[15,1,0,15])
        self.assertEqual([a.level_floor(p,128) for p in (-1,-15,-16,16)],[15,1,0,15])
        for args in ((0,0),(1<<31,0),(-2147483649,0),(1,-1),(-1,256),(1,True),(1.0,0)):
            self.assertRaises(ValueError,a.level_floor,*args)

    def test_clock_edges(self):
        for tx in (74,84):
            for floor in (1179,1232,1247,1330,1465,1532):
                for nominal in (3000,32768):
                    for level in range(16):
                        k = (2+level)*3001
                        row = a.clock(tx,floor,nominal,k)
                        c = row['counter']
                        b = row['agePlusCounter']-c
                        p = c+tx+185+4
                        self.assertLess(b+p+1,k)
                        for order in (nominal,65279,65280,100000):
                            first = a.cut.resume.first(order,a.d.retry(b,p,level))
                            self.assertEqual(first-c-4,floor)
                            below = a.cut.resume.first(order,a.d.retry(b+1,p,level))
                            self.assertEqual(below-c-4,floor-1)
                        self.assertEqual(a.cut.resume.first(nominal,0)-(c+1)-4,floor-1)
                        self.assertLess(c+tx+386+4+128,nominal)
        self.assertIsNone(a.clock(84,1232)['agePlusCounter'])
        for args in ((75,1300),(84,1178),(74,1533),(84,1300,2999),
                     (84,1300,32769),(74,1300,3000,6001),(74,1300,3000,54018)):
            self.assertRaises(ValueError,a.clock,*args)

    def test_foreground_and_orders(self):
        rows = a.rows()
        self.assertEqual(len(rows),28)
        for key,row in rows.items():
            settings = key.startswith('settings/')
            reason,tx,mask,mode,kind = key.split('/')
            h,obs,e1,e2 = a.cut.s.MODES[mask]
            price = (234,240,241,317)[a.cut.REASONS.index(reason)]+h+3*obs+e1+e2
            tail = a.TAILS[mode][int(kind=='unsplit')]
            m = int(tx)+tail+price
            self.assertEqual((row['first'],row['mask']),(m,price))
            self.assertEqual(row['third'],max(1280,m+34))
            self.assertEqual(row['remaining'],1246-tail-price)
            floor,delta = row['timer'],row['third']-1280
            def reject(t,extra):
                if settings:
                    return brute(m,t,extra)[0]
                offsets = (0,1,2,7,9,11,12,17)
                return a.cut.term.prefixes(tuple(m+i for i in offsets),t,extra)[0]
            self.assertFalse(reject(floor,delta),key)
            if delta:
                self.assertTrue(reject(floor,delta-1),key)
            if floor>1179:
                self.assertTrue(reject(floor-1,delta),key)
        heat = rows['heatWait/84/bothZeroNoDirIdle/largeTurn/unsplit']
        self.assertEqual([heat[k] for k in ('timer','first','third','agePlusCounter')],
                         [1247,1246,1280,49766])
        self.assertEqual(rows['heatWait/84/bothZeroNoDirIdle/large/unsplit']['third'],1283)

    def test_filtered_paths(self):
        # A long dead end and a disconnected predecessor cannot be used.
        g = nx.DiGraph()
        points = [(x,) for x in (0,a.P,a.S,a.WRITE,a.RETI,7)]
        start,p,s,w,end,other = points
        for u,v,t in ((start,p,8),(p,s,9),(start,s,2),(s,w,4),(w,end,5),(other,s,200)):
            g.add_edge(u,v,ticks=t)
        self.assertEqual(a.intervals(g,start,end,{}),
                         dict(probe=(8,8),sample=(2,17),write=(6,21),tail=31))
        for gates,omit in (({0:a.S},()),({a.P:7},()),({},(a.P,))):
            row = a.intervals(g,start,end,gates,omit)
            self.assertIsNone(row['probe'])
            self.assertEqual(row['tail'],16)
        self.assertRaises(AssertionError,a.intervals,g,start,end,{a.S:7})

    def test_model_changes(self):
        with patch.object(a.d,'SKEW',3):
            self.assertRaises(AssertionError,a.clock,74,1247)
        with patch.object(a.wire.term,'TICKS',150):
            self.assertRaises(AssertionError,a.rows)
        with patch.dict(a.K,largeTurn=6002):
            self.assertRaises(AssertionError,a.cadence)
