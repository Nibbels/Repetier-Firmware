from unittest import TestCase

import networkx as nx

from joint import wait_rxjoin as j


class Join(TestCase):
    def test_motion(self):
        motion = j.motion()
        self.assertEqual(motion,dict(last=1402,x=30,entry=987,energy=1431309,
                                     rate=1196,delay=14659,reserved=9223369,lead=2,remaining=31))
        denom = motion['entry']+motion['rate']
        self.assertLess((motion['delay']-1)*denom,32000000)
        self.assertGreaterEqual(motion['delay']*denom,32000000)
        self.assertEqual(j.l.c.tail_period(1401,987),motion['delay'])
        self.assertEqual((-4*1401)%1402-4,0)

    def test_profile(self):
        for i in range(130):
            slots = bytearray(j.N16+j.N17)
            slots[i] ^= 1
            self.assertRaises(ValueError,j.motion,slots[:65],slots[65:])
        self.assertRaises(ValueError,j.motion,j.N16[:-1],j.N17)

    def test_routes(self):
        old,new = [j.gates(k) for k in ('old','new')]
        self.assertEqual(old|{0x2ee1a:0x2ee1c},new)
        self.assertEqual(old[0x2ee1a],0x2ee70)
        for k in (None,'plain','short'):
            self.assertRaises(ValueError,j.gates,k)

    def test_missing_graph(self):
        graph=nx.DiGraph()
        nx.add_path(graph,[j.w.START,j.w.END])
        for kind in ('old','new'):
            self.assertRaises(AssertionError,j.restrict,graph,kind,{})
