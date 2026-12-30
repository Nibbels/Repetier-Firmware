import itertools
import unittest
from unittest.mock import patch

from joint import wait_rxwindow as w


class TestBounds(unittest.TestCase):
    def setUp(self):
        self.rows = [(100,222,1),(740,774,2),(1380,1413,3)]
        self.limits = [(80,400),(730,800),(1378,1400)]
        self.wins = [(90,189),(710,741),(1350,1380)]
        self.gaps = [0,640,640]

    def spans(self):
        return w.bounds(self.rows,self.wins,self.limits,self.gaps)

    def test_both_directions(self):
        self.assertEqual(self.spans(),[(90,100),(730,740),(1378,1380)])
        self.assertEqual(w.metrics(self.rows,self.spans()),
                         dict(bytes=3,movable=3,maxAge=132,maxWidth=10,twoPending=0))

    def test_extrema_match_enumeration(self):
        ranges = [range(98,103),range(737,742),range(1378,1383)]
        for lo in itertools.product(*[range(r.start,min(r)+3) for r in ranges]):
            windows = list(zip(lo,[102,741,1382]))
            reads = [(100,135,0),(740,774,1),(1380,1415,2)]
            step = 640
            valid = [s for s in itertools.product(*ranges)
                     if all(a<=v<=b for v,(a,b) in zip(s,windows))
                     and s[1]-s[0]>=step and s[2]-s[1]>=step]
            self.assertEqual(w.bounds(reads,windows,windows,[0,step,step]),
                             [(min(v),max(v)) for v in zip(*valid)])

    def test_earlier_while_prior_read_waits(self):
        self.rows[0] = (100,740,1)
        self.wins[0] = (80,707)
        self.assertEqual(w.metrics(self.rows,self.spans())['twoPending'],1)

    def test_boundary_inclusive_and_first_bad_age(self):
        row = [(5,1280,0)]
        self.assertEqual(w.bounds(row,[(1,1247)],[(0,1247)],[0]),[(1,1247)])
        self.assertRaises(AssertionError,w.bounds,row,[(0,1247)],[(0,1247)],[0])

    def test_shape_and_bounds(self):
        for name,value in [('wins',[]),('gaps',[0,639,640]),('gaps',[0,641,640]),
                           ('wins',[(101,189),*self.wins[1:]]),
                           ('wins',[(90,190),*self.wins[1:]]),
                           ('limits',[(80,99),*self.limits[1:]])]:
            with patch.object(self,name,value):
                self.assertRaises(AssertionError,self.spans)


class Decisions(unittest.TestCase):
    def test_priority_and_defer(self):
        u = object.__new__(w.Decisions)
        u.mem = {0xc1:0x90}
        u.host,u.fifo,u.cy,u.skip = [],[],5,False
        u.flag = lambda bit: True
        u.start_decisions()
        def step(t,vector):
            u.pc,u.cy = vector*4,t
            with patch.object(w.watch.Pause,'boundary',return_value=bool(vector)):
                self.assertEqual(u.boundary(80),bool(vector))
        step(9,0)
        step(10,26)
        u.skip = True
        step(11,0)
        u.skip = False
        u.fifo = [(11,42)]
        for n in (17,21,22,23):
            step(n,n)
        step(35,25)
        self.assertEqual(u.rx_windows,[(11,35)])
        with self.assertRaises(AssertionError):
            step(40,26)

    def test_forbidden_uart_access(self):
        u = object.__new__(w.Decisions)
        u.rx_floor,u.irq = 3,[]
        self.assertRaises(AssertionError,u.read,0xc0)
        self.assertRaises(AssertionError,u.read,0xc6)
        self.assertRaises(AssertionError,u.write,0xc0,0)
        self.assertRaises(AssertionError,u.write,0xc1,16)
