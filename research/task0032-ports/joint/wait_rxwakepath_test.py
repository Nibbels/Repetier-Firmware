from unittest import TestCase
from unittest.mock import patch

import networkx as nx

from joint import wait_rxwakepath as p


class WakePath(TestCase):
    def setUp(self):
        self.ins = {
            0x31452:('sei',''),0x30cb0:('in','r17, 0x3f'),0x30cb2:('cli',''),
            0x8b54:('in','r18, 0x3f'),0x8b56:('cli',''),0x8b68:('out','0x3f, r18'),
            0x30cbe:('out','0x3f, r17'),0x3147c:('cli',''),0xe69c:('out','0x3f, r0')}
        self.g = nx.DiGraph()
        points = [p.w.START[0],0xe792,0x31452,*range(0x31454,0x31468,2),
                  0x30cb0,0x30cb2,0x8b54,0x8b56,0x8b58,0x8b68,0x8b6a,
                  0x30cbe,0x30cc0,0x30cc2,0x3147c,0xe8fa,0xe912,0xe69c,p.w.END[0]]
        nx.add_path(self.g,[(pc,()) for pc in points])

    def op(self,pc):
        return self.ins.get(pc,('nop',''))

    def test_restore(self):
        lower,upper = p.windows(self.g,self.op)
        self.assertEqual(upper-lower,{(0x30cc0,())})
        self.assertTrue({(pc,()) for pc in (0x30cb2,0x30cc2,0x3147c)}<=lower)
        self.assertFalse(upper&{(pc,()) for pc in (0x31454,0x8b54,0x8b6a,0xe8fa,0xe912)})
        self.assertEqual(len(lower),13)

    def test_clobbers(self):
        for pc,inst in ((0x8b58,('mov','r18, r17')),(0x8b58,('movw','r18, r20')),
                        (0x8b6a,('movw','r16, r26')),(0x30cb2,('nop',''))):
            with patch.dict(self.ins,{pc:inst}):
                self.assertRaises(AssertionError,p.windows,self.g,self.op)

    def test_timing(self):
        def measure():
            return p.measure(self.g,self.op,lambda u,v:2,'wake')
        row = measure()
        self.assertEqual((row['minimum'],row['slots']),(13,14))
        self.assertEqual(row['head'],12)
        self.assertEqual(row['write']-row['probe'],4)
        self.assertEqual(row['full']-row['last'],row['ret'][0])
        self.g.add_edge((0x3147c,()),(0xe912,()))
        self.assertRaises(AssertionError,measure)

    def test_wrong_owner(self):
        self.assertRaises(ValueError,p.restrict,self.g,'ready')
        self.ins[0x8b58] = ('out','0x3f, r16')
        self.assertRaises(AssertionError,p.windows,self.g,self.op)
