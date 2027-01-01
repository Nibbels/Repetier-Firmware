"""Mutation checks for Timer1 stores and the five-opening prefix."""
import unittest

import networkx as nx
from parallel.d import x_stores as x


def chain(*pcs):
    g = nx.DiGraph()
    nodes = [(p,()) for p in pcs]
    nx.add_path(g,nodes)
    return g


def audit(ops):
    g = nx.DiGraph()
    nx.add_path(g,[((p,()),0) for p in ops])
    return g, {p:(2,*pair) for p,pair in ops.items()}


class Tests(unittest.TestCase):
    def test_timer_and_balance(self):
        for op in (('sts','0x0A35, r24'),('sts','0x0A45, r24'),
                   ('out','0x27, r22'),('sbi','0x15, 1'),('cbi','0x15, 0'),
                   ('sts','0x006e, r24'),('std','Y+2, r24'),('xch','Z, r18')):
            with self.subTest(op=op), self.assertRaises(ValueError):
                x.writes(*audit({10:op}))
        self.assertEqual(x.writes(*audit({10:('out','0x3f, r25')})),({10},1))

    def test_fixed_pointer(self):
        ops = {0xdb5c:('ldi','r30, 0xec'),0xdb5e:('ldi','r31, 0x07'),**x.INDIRECT}
        g,ins = audit(ops)
        self.assertEqual(x.writes(g,ins),(set(ops),0))
        g.add_edge(((0xdb5c,()),0),((0xdb60,()),0))
        with self.assertRaises(ValueError):
            x.writes(g,ins)
        with self.assertRaises(ValueError):
            x.writes(*audit(ops|{0xdb5e:('ldi','r31, 0x0a')}))

    def test_early_return(self):
        g = chain(10,12,14,16,18,20)
        blocked = {(20,())}
        result = x.prefix(g,blocked,lambda a,b:1,{})
        self.assertEqual(result[1],[8,9,10,11,12])
        g.add_edge((16,()),(20,()))
        with self.assertRaisesRegex(ValueError,'4 admissions'):
            x.prefix(g,blocked,lambda a,b:1,{})

    def test_skip_optional_gate(self):
        g = chain(10,12,14,0xe7ba,18,20)
        result = x.prefix(g,set(),lambda a,b:2,{})
        self.assertEqual(result[1],[8,10,12,16,18])

    def test_costs(self):
        active = x.x_gap.bound(x.x_gap.REGULAR)
        self.assertEqual(active['afterOld'][-1],2210)
        self.assertEqual(active['reti'][-1],2877)
        self.assertEqual(x.x_gap.bound((202,203,204,381,486))['reti'][-1],2847)


if __name__ == '__main__':
    unittest.main()
