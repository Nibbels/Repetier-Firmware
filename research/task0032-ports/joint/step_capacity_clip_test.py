"""Brute-force paths and E intervals independently of the two-layer graph."""
from itertools import product
import unittest

import networkx as nx

from joint import step_capacity_clip as c


def explicit(lines,sign,repeat):
    clock = 0
    events = []
    for _ in range(3 if repeat else 1):
        for key,n,e,r in lines:
            if not e:
                continue
            h,extra = c.COST[key]
            balance = 0
            for i in range(n):
                balance -= abs(e)
                if balance<0:
                    balance += n
                    charge = c.f.UNIT+r if e*sign>0 else -c.f.UNIT
                    events.append((clock,clock+h+extra-54*(i==n-1),charge))
                    clock += extra
                clock += h-54*(i==n-1)
    peak = 0
    for i,(_,start,initial) in enumerate(events):
        if initial<0:
            continue
        units = 0
        for end,_,value in events[i:]:
            units += value
            pulses = max(0,(end-start-19585+2603)//2604)
            peak = max(peak,1+(units+c.f.UNIT-1)//c.f.UNIT-pulses)
    return peak


class Projected(unittest.TestCase):
    def test_graph(self):
        # Every subsequence is a path. Force each possible interior
        # opening mask and every possible marker on these paths.
        h = nx.DiGraph()
        for i in range(7):
            for j in range(i+1,8):
                h.add_edge(i,j,cycles=(13*i+7*j)%10+1)
        for mask in range(64):
            blocked = {7} | {i+1 for i in range(6) if mask>>i & 1}
            expected = [10**6]*8
            for path in nx.all_simple_paths(h,0,7):
                total = partial = 0
                for u,v in zip(path,path[1:]):
                    partial += h[u][v]['cycles']
                    if v not in blocked:
                        total += min(partial,10)
                        partial = 0
                total += min(partial+5,6)
                for i in path:
                    expected[i] = min(expected[i],total)
            a = c.layers(h,blocked,7,gap=10,prefix=4)
            head = nx.single_source_dijkstra_path_length(a,(0,False),weight='cost')
            tail = nx.single_source_dijkstra_path_length(a.reverse(copy=False),'done',weight='cost')
            for i,v in enumerate(expected):
                self.assertEqual(v,min(head[u]+tail[u] for u in ((i,False),(i,True)) if u in head))

    def test_signed_windows(self):
        pool = (('X',5,1,c.f.UNIT),('XYZ',10,-3,c.f.AUTO),('any',6,0,0),
                ('any',9,-9,c.f.UNIT),('XYZ',21,15,0),('X',2,-1,c.f.AUTO))
        for lines in product(pool,repeat=3):
            for repeat in (False,True):
                profile = lines+((('X',160,2,0),) if repeat else ())
                for sign,u in zip((1,-1),c.bound(profile,repeat=repeat),strict=True):
                    self.assertLessEqual(explicit(profile,sign,repeat),u)
        self.assertEqual(c.examples()['mixed'],(11,19))

    def test_excess(self):
        for row in product((-5,-1,0,3),repeat=5):
            for repeat in (False,True):
                if repeat and sum(row)>0:
                    self.assertRaises(ValueError,c.excess,row,repeat)
                else:
                    values = row*(2 if repeat else 1)
                    explicit_max = max(sum(values[i:j]) for i in range(len(values))
                                       for j in range(i,len(values)+1))
                    self.assertEqual(c.excess(row,repeat),explicit_max)

    def test_quantized_thresholds(self):
        self.assertEqual(c.allowance('XYZ',3,1),811800)
        for key,r in (('XYZ',811800),('X',1684808)):
            self.assertEqual(c.allowance(key,3,-1),r)
            c.bound([(key,3,-1,r)],repeat=True)
            self.assertRaises(ValueError,c.bound,[(key,3,-1,r+1)],repeat=True)
        for key,n,e,r in (('Y',7,1,1),('X',0,0,0),('X',1,-2,0),('XYZ',1,1,True),
                          ('any',1,1,-1),('any',1,1,c.f.UNIT+1)):
            self.assertRaises(ValueError,c.bound,[(key,n,e,r)])
        self.assertRaises(ValueError,c.bound,[],repeat=2)
        self.assertGreater(c.bound([('any',10000,10000,c.f.UNIT)])[0],16382)


if __name__=='__main__':
    unittest.main()
