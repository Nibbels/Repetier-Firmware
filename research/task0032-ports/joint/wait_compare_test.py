from itertools import product
import unittest

from joint import wait_compare as a


class CompareGrid(unittest.TestCase):
    def test_domain_and_flags(self):
        for code in (172,202,184.0,False):
            with self.assertRaises(ValueError):
                a.flag(code)
        self.assertEqual(list(map(a.flag,(173,183,184,192,200,201))),
                         [-2496,-1856,-1792,-1280,-768,-704])

    def test_rearm(self):
        # Equivalent calculation with explicit timer counter and byte wrap.
        for first in range(-1891,-702):
            counter = (213+(first+184)//64)%256
            new = (counter+37)&255
            self.assertEqual(a.following(first),(new+1-213)*64)
        self.assertEqual([a.following(t) for t in (-1808,-1733,-763,-704)],
                         [768,832,1792,1856])

    def test_balance(self):
        self.assertEqual(sum(a.leaves(c)*80 for c in a.CODES),3520)
        for c in range(173,202):
            losses = sum(a.predicted(c,x,d,r) for x,d,r in
                         product(range(1,11),(False,True),(False,True)))
            self.assertEqual(losses,22 if 184<=c<=200 else 0)

    def test_fifo_ties(self):
        for d in (False,True):
            tied, = [x for x in range(1,11) if a.predicted(200,x,d,False)!=a.predicted(200,x,d,True)]
            self.assertEqual(a.p.frames(tied)[9][0]-a.p.ZERO,2111+2*d)
