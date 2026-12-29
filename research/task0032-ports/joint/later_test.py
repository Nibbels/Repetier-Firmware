"""Controls for the repeated-TX bounds. Run with assertions enabled."""
from itertools import product
import unittest

import networkx as nx

from joint import later


def chain(*weights,gate=None):
    nodes = [(later.GATE if k==gate else k,) for k in range(len(weights)+1)]
    graph = nx.DiGraph()
    graph.add_weighted_edges_from((nodes[i],nodes[i+1],t) for i,t in enumerate(weights))
    return graph


class Later(unittest.TestCase):
    def test_write_then_transfer(self):
        # Two immediate services are possible with an idle shifter.
        # The third has to wait for the transfer at 42 + 640.
        key = (2,0,0,0,0,0)
        near = later.walk(chain(1,512))
        exact = later.walk(chain(1,513))
        self.assertEqual((near[key][0],exact[key][0]),(1,0))
        self.assertNotIn(key,later.intersect(0xec26,near,84))
        self.assertIn(key,later.intersect(0xec26,exact,84))
        # A late second write must still pay its own 42 cycles.
        self.assertEqual(later.walk(chain(800,1))[key][0],42-84-1)

    def test_next_rx_boundary(self):
        key = (1,0,0,0,1,0)
        # Prior RX completion at t=1 permits another at t=641.
        for price in (74,84):
            last = 641-price-84-1-82
            self.assertNotIn(key,later.intersect(0xec26,later.walk(chain(1,last-1)),price))
            self.assertIn(key,later.intersect(0xec26,later.walk(chain(1,last)),price))

    def test_gated_selection(self):
        normal = later.walk(chain(1,1))
        gated = later.walk(chain(1,1,gate=1))
        self.assertEqual(gated.keys(),{(1,1,0,0,0,0)})
        self.assertLess(gated.keys(),normal.keys())
        self.assertEqual(next(iter(gated.values()))[2],2320)

    def test_partial_orders(self):
        # Absolute clocks for short schedules with a known first TX.
        # No merging, and shorter service times than the upper bounds.
        weights = (1,10,635,2,151)
        claimed = later.walk(chain(*weights))
        costs = dict(T=74,A=180,B=695,O=80,R=70,H=100,I=0)
        for word in product(costs,repeat=len(weights)-1):
            n,a,b,o,r,h = (('T',*word).count(ch) for ch in 'TABORH')
            if max(b,o,h)>1:
                continue
            now,shift,rx,advance = 0,None,1,1
            for letter,dt in zip(('T',*word),weights,strict=True):
                if letter=='T':
                    if shift is not None and shift>now:
                        break
                    shift = max(now+42,shift+640 if shift is not None else 0)
                if letter=='A':
                    if now<advance:
                        break
                    advance = now+costs[letter]+2321
                if letter=='R':
                    if now<rx:
                        break
                    rx += 640
                if letter in 'TH':
                    rx = max(rx,now+1)
                if letter in 'THBOR':
                    advance = max(advance,now+1)
                now += costs[letter]+dt
            else:
                expected = (shift-now,rx-now,advance-now,-now)
                actual = claimed[n,a,b,o,r,h]
                self.assertTrue(all(x<=y for x,y in zip(actual,expected,strict=True)))

    def test_marker_and_grid(self):
        self.assertEqual(later.ring()['3'],dict(minimumFill=3,maxFillFor74=7))
        self.assertEqual([later.ring_limit(True,n,3) for n in (2,3,7,8)],[0,61,74,84])
        self.assertEqual(later.ring_limit(False,63,3),0)
        for n in range(1,64):
            for marker in range(1,65):
                ticks = sum(78 if i<marker else 84 if i==marker else 74
                            for i in range(1,n+1))
                self.assertLessEqual(ticks,later.tx_charge(n))
        self.assertGreater(2*84,later.tx_charge(2))
        self.assertEqual(later.horizon(),3797)
        self.assertIn((-4032,3),later.carry.overlaps(0,4032))
        rows = dict(later.counts(693,10,84))
        self.assertTrue(all(not o or b for _,_,b,o,*_ in rows))
        self.assertFalse(any(n>=3 and not a and not b for n,a,b,*_ in rows))
        self.assertTrue(any(n>=3 and not a for n,a,*_ in rows))

    def test_returned_offer(self):
        # A run of one-cycle instructions ends in at most one RX after
        # the previous TX. Its first possible successor is at 1281.
        times = list(range(136))
        clean = later.offered(times,84,True)
        self.assertEqual(clean['maxElapsed'],681+3+233+111+82)
        self.assertLess(clean['maxElapsed']+84,1281)
        self.assertEqual(clean['ageSlots'],2)
        self.assertEqual(clean['earliestA'],2321-(681-75-121)-2-111-82)
        self.assertEqual(later.offered(times,84)['earliestA'],623)
        # Stretch the two-opening interval by a single clock.
        self.assertEqual(later.offered([t+1 for t in times],84,True)['earliestA'],1640)

    def test_reverse_overlap(self):
        # Different branches may consume the longest times at different
        # depths. Keep all branch totals and retain the shorter entry too.
        graph = nx.DiGraph()
        graph.add_weighted_edges_from([(0,1,10),(0,2,5),(1,3,2),(2,3,4)])
        graph = nx.relabel_nodes(graph,{i:(i,) for i in graph})
        def distance(u,v):
            return graph[u][v]['weight']
        from unittest.mock import patch
        with patch.object(later.txready,'PRIOR',{3:1}):
            table = later.suffixes(graph,(0,),{(3,)},set(),distance,depth=3)
            self.assertEqual(table[3],[0,4,12,12])
            table = later.suffixes(graph,(0,),{(3,)},{(1,)},distance,depth=3)
            self.assertEqual(table[3],[0,12,12,12])

    def test_terminal_sufficiency(self):
        rows = [['0xec26','0x1',2,[[200,2]]],['0xec26','0x2',3,[[200,1]]],
                ['0xe802','0x3',4,[]]]
        sites = {'0xec26':dict(earliestA=dict(p=200)),'0xe802':dict(earliestA={})}
        self.assertEqual(later.residual(rows,sites,'p'),[rows[0][:3],rows[2][:3]])
        sites['0xec26']['earliestA']['p'] -= 1
        self.assertEqual(len(later.residual(rows,sites,'p')),3)


if __name__=='__main__':
    unittest.main()
