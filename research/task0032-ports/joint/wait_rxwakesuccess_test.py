from unittest import TestCase

import networkx as nx

from joint import wait_rxwakesuccess as p


class Success(TestCase):
    def test_exit(self):
        for fixed in (0x8d,0x8f):
            for end in (0,1,987,14939,14940,65535):
                data = bytearray(p.SLOT)
                data[0] = fixed
                data[56:58] = end.to_bytes(2,'little')
                if end<=14939:
                    self.assertEqual(p.period(data),47338)
                else:
                    self.assertRaises(ValueError,p.period,data)

    def test_other_move(self):
        for k in (0,1,2,3,4,16,48,52,54,58,60,64):
            data = bytearray(p.SLOT)
            data[k] ^= 0x20
            self.assertRaises(ValueError,p.period,data)
        self.assertRaises(ValueError,p.period,p.SLOT[:-1])

    def test_source_slot(self):
        mem = bytearray(8704)
        mem[p.B:p.B+65] = p.SLOT
        def slot():
            return p.checked_sample(lambda *args:{},None,mem,None)
        self.assertEqual(slot()['slotBytes'],p.SLOT.hex())
        mem[p.B+56] ^= 1
        self.assertRaises(ValueError,slot)

    def test_backedge(self):
        g = nx.DiGraph()
        u,v = (0xddf8,()),(0xddd6,())
        nx.add_path(g,[p.w.START,v,u,p.w.END])
        g.add_edge(u,v)
        cuts = {(u[0],v[0]):dict(backedgeBudget=14)}
        self.assertRaises(AssertionError,p.unfold,g,cuts)
        self.assertRaises(ValueError,p.unfold,g,{})

    def test_restore(self):
        g = nx.DiGraph()
        nx.add_path(g,[(pc,()) for pc in (p.w.START[0],0x313aa,0x313ac,0x313c4,p.w.END[0])])
        def op(pc):
            return ('nop','')
        self.assertRaises(AssertionError,p.windows,g,op)
