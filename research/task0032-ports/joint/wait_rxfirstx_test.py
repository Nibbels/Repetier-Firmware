from unittest import TestCase

import networkx as nx

from joint import wait_rxfirstx as p


class FirstX(TestCase):
    def test_positions(self):
        self.assertEqual(p.trajectory(),dict(bookings=[1,351],first=19608,second=15045,last=1265))
        for k in (0,-1,True,351,3.0):
            self.assertRaises(ValueError,p.period,k)
        self.assertEqual(max(k for k in range(1,351) if p.period(k)+575>=3000),94)

    def test_ceil_and_roots(self):
        # Independent check of the integer square-root and reciprocal boundaries.
        root = 0
        for k in range(1,352):
            while (root+1)**2<=k*457140:
                root += 1
            if k>1:
                duration = p.period(k-1)
                self.assertLess((duration-1)*(prev+root),32000000)
                self.assertGreaterEqual(duration*(prev+root),32000000)
            prev = root

    def test_no_other_geometry(self):
        slot = bytearray(p.s.SLOT)
        slot[56:58] = (14939).to_bytes(2,'little')
        self.assertEqual(p.trajectory(slot),p.trajectory())
        for pos in (3,4,16,48,52,54,58,60):
            slot[pos] ^= 1
            self.assertRaises(ValueError,p.trajectory,slot)
            slot[pos] ^= 1

    def test_cut(self):
        mem = bytearray(8704)
        mem[p.s.B:p.s.B+65] = p.s.SLOT
        for a,b,n in ((0x352,0x3f800000,4),(0x6b1,35047,4),(0xa46,1432,4),(0xa4e,1432,4),
                      (0x462,256,4),(0xa3a,36,4),(0xa42,0x04010000,4)):
            mem[a:a+n] = b.to_bytes(n,'little')
        def check():
            return p.checked_sample(lambda *args:{},None,mem,None)
        self.assertEqual(check()['xy'],[1432,0])
        for pos in (0x345,0x346,0x352,0x356,0x6b1,0x7da,0x7de,0xa42,0xa43,0xa44,0xa4e):
            mem[pos] ^= 1
            self.assertRaises(ValueError,check)
            mem[pos] ^= 1

    def test_disconnected_and_missing_loop(self):
        g = nx.DiGraph()
        nx.add_path(g,[p.w.START,p.w.END])
        self.assertRaises(AssertionError,p.restrict,g,True,True)
        self.assertRaises(AssertionError,p.unfold,g,{})

