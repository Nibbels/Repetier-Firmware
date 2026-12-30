import unittest

import networkx as nx

from joint import wait_rxsum as check


class Sum(unittest.TestCase):
    def test_before_publication(self):
        for cutoff in (34861,35157,36240):
            self.assertEqual(check.window(23,cutoff),31)
        for args in ((23,36241),(23,34860),(24,35157),(23.0,35157),(23,35157.0)):
            self.assertRaises(ValueError,check.window,*args)

    def test_both_overwrites(self):
        start = check.RESTART
        keys,plain = sorted(check.DIES[14])
        graph = nx.DiGraph([((start,()),(pc,())) for pc in (keys,plain)])
        ops = {start:('lds','r24, 0x007a'),keys:('lds','r14, 0x0c27'),plain:('pop','r14')}
        self.assertEqual(check.live(graph,ops.get,14),3)
        for op in (('sts','0x04ce, r14'),('sbrc','r14, 1'),('movw','r18, r14'),('call','0x8b54')):
            ops[start] = op
            self.assertRaises(AssertionError,check.live,graph,ops.get,14)
        ops[start] = ('lds','r24, 0x007a')
        ops[keys] = ('lds','r15, 0x0c27')
        self.assertRaises(AssertionError,check.live,graph,ops.get,14)

    def test_no_escape(self):
        start = check.RESTART
        graph = nx.DiGraph([((start,()),(pc,())) for pc in check.DIES[25]])
        def op(pc):
            return ('pop','r25') if pc!=start else ('ori','r24, 0x50')
        self.assertEqual(check.live(graph,op,25),3)
        for extra in (start,0xe27a):
            broken = graph.copy()
            broken.add_edge((start,()),(extra,()))
            self.assertRaises(AssertionError,check.live,broken,op,25)
