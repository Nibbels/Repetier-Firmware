from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from joint import wait_ackgap as gap


class Partition(TestCase):
    def test_all_short_partitions(self):
        for n in range(1,11):
            costs = {(i,j):(i*i+j*13+3*i*j)%15 for j in range(1,n+1) for i in range(j)}
            choices = []
            for cuts in product((False,True),repeat=n-1):
                path = (0,)+tuple(i for i,yes in enumerate(cuts,1) if yes)+(n,)
                choices.append((sum(costs[p] for p in zip(path,path[1:])),path[1:]))
            self.assertEqual(gap.minimum(costs,n),min(choices))

    def test_split_counterexample(self):
        edges = {(i,j):7 for j in range(1,23) for i in range(j)}
        for p in ((0,5),(5,11),(11,17),(17,22)):
            edges[p] = 2 if p[0] in (0,5) else 1
        self.assertEqual(gap.minimum(edges),(6,(5,11,17,22)))
        edges[17,22] += 2
        self.assertEqual(gap.minimum(edges),(7,(22,)))

    def test_invalid(self):
        for n in (0,23,True):
            self.assertRaises(ValueError,gap.minimum,{},n)
        for x in (-1,True,0.5):
            self.assertRaises(ValueError,gap.minimum,{(0,1):x},1)
        for a,b in (([640],900),([900],900),([],500),([800,700],901)):
            self.assertRaises(ValueError,gap.required,a,b)


class Foreground(TestCase):
    def test_hidden_interval(self):
        # A nonempty TX at the end needs one competitor per uncovered point.
        upper = 2000
        with patch.object(gap.column,'bound',return_value=(0,0)):
            self.assertEqual(gap.required([641,1207],upper),(1,1,1,1))
            self.assertEqual(gap.required([641,1208],upper),(1,1,2,2))
            self.assertEqual(gap.required([641,1250],upper),(2,2,2,2))
        with patch.object(gap.column,'bound',return_value=(0,1)):
            self.assertEqual(gap.required([641],upper),(0,0,0,0))

    def test_deadline_and_mask(self):
        # Remove the variable path on both polls, preserving common instants.
        trace = [(0xd4c0,228,1),(0xd476,259,1),(gap.READ,332,1),
                 (0xd4c0,892,1),(0xd476,923,1)]
        times = [651,652,653,891,892,905,922,923,924]
        with patch.object(gap.ack,'eligible',return_value=times):
            self.assertEqual(gap.project(None,trace,1000,False),([641,879,899,900],976))
            self.assertRaises(AssertionError,gap.project,None,trace,1000,True)
            trace[-1] = (0xd476,922,1)
            self.assertRaises(AssertionError,gap.project,None,trace,1000,False)

    def test_frame_shape(self):
        for line in gap.LINES:
            data = gap.PACKETS[line-15]
            self.assertEqual(len(data),22)
            self.assertEqual(data[:8],bytes((0xcd,0x11,0,0,line,0,1,0)))
            self.assertEqual(len(gap.reply(line)),7)
            self.assertEqual((sum(data[:20])%255,
                              sum((20-i)*x for i,x in enumerate(data[:20]))%255),
                             tuple(data[20:]))
        for i,j in ((-1,1),(0,23),(17,17),(3,2)):
            self.assertRaises(ValueError,gap.Visit.setup,SimpleNamespace(),17,i,j)
