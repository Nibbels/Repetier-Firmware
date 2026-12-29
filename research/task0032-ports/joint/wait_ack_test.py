"""Small independent checks for projected transmission windows."""
from itertools import combinations, combinations_with_replacement
from types import SimpleNamespace
from unittest import TestCase

from joint import wait_ack as w


class Windows(TestCase):
    def test_all_subsets(self):
        for size in range(8):
            for points in combinations(range(7),size):
                for span in range(4):
                    # Enumerate placements including starts between points.
                    want = [min(sum(not any(s<=t<=s+span for s in starts) for t in points)
                            for starts in combinations_with_replacement(range(7),n))
                            for n in range(4)]
                    self.assertEqual(w.missed(points,3,span),want)

    def test_closed_and_order(self):
        self.assertEqual(w.missed([0,640,641,1281],2),[4,2,0])
        for args in (([1,1],1),([3,1],0),([-1],0),([True],1),([],0,-1),([],-2)):
            self.assertRaises(ValueError,w.missed,*args)

    def test_timer(self):
        self.assertEqual(w.cutoff(14400,2000),25857)
        self.assertEqual(w.cutoff(12499,99),25857)
        self.assertEqual(w.cutoff(12500,0),257)
        self.assertEqual(w.cutoff(80,79),12500*256+1)
        for args in ((14400,1899),(14400,14400),(-1,1),(8,65536),(0,0,0)):
            self.assertRaises(ValueError,w.cutoff,*args)

    def test_blocked(self):
        stream = [('nop',()),('sei',()),('nop',()),('out',('0x3f','r0')),
                  ('nop',()),('out',('0x3e','r0')),('cli',()),('nop',())]
        img = SimpleNamespace(code={i:(2,op,arg,'') for i,(op,arg) in enumerate(stream)})
        trace = [(i,i,i not in (1,7)) for i in range(len(stream))]
        self.assertEqual(list(w.eligible(img,trace)),[3,5,6])

    def test_cheap_vectors(self):
        lower = {17:149,21:121,22:232,23:80,25:66}
        for t in (0,639,640,16383,16384,25857):
            r,o = 4+t//640,2+t//16384
            for n in (0,1,r,r+1,r+o,r+o+1,169):
                self.assertEqual(w.lower_bound(100,n,t,lower),
                                 100+sum(([66]*r+[80]*o+[121]*n)[:n]))
        self.assertEqual(w.lower_bound(8096,169,25857,lower),26002)

    def test_shortest(self):
        img = SimpleNamespace(code={
            4:(2,'sbrs',(),''),6:(4,'call',(),''),10:(2,'brne',('18',),''),
            12:(2,'push',(),''),14:(2,'pop',(),''),16:(2,'rjmp',('18',),''),
            18:(2,'reti',(),'')})
        self.assertEqual(w.shortest(img,1,lambda s:int(s.split()[0])),14)
        img.code[4] = (2,'ijmp',(),'')
        self.assertRaises(AssertionError,w.shortest,img,1,None)
