"""X44 E interrupt positions and the two serial deadlines."""
from types import SimpleNamespace
from unittest import TestCase

from joint import wait_erx as w


class Order(TestCase):
    def test_deadlines(self):
        for mode,price in (('wait36',156),('wait40',156),('idle',145),('step',231)):
            for before in (0,1):
                cost,first = w.condition(mode,before)
                self.assertEqual(cost,price)
                read = 1120+(0 if before else cost+2)
                self.assertLess(read,1280+first)
                self.assertEqual(first,74 if (mode,before)==('step',0) else 1)
        for args in (('idle',2),('unknown',1),('step',True)):
            self.assertRaises(ValueError,w.condition,*args)

    def test_prefix(self):
        self.assertEqual(w.g.wait_train.plan('negative',84,63,own=w.Active.own),(78,36))
        self.assertEqual(w.g.wait_train.plan('negative',84,63),(78,34))
        for mode,before,d in [('step',0,73),('step',1,85),('idle',0,0)]:
            cpu = w.Active(SimpleNamespace(initial=bytearray(0x2200)))
            self.assertRaises(AssertionError,cpu.dispatch,None,None,mode,before,d)

    def test_merge(self):
        pcs = [0xe438,0xec26,0x29f80,0xe7b2,0xd8cc,0xd990,0xda80]
        result = dict(early=dict(cases=599),compare=dict(prices=w.early.e.PRICES))
        row = result,pcs
        self.assertFalse(w.merge([row]*4)['releaseProof'])
        for bad in ([row]*3,[(result,pcs[:-1])]*4,[row]*3+[(result|dict(early={}),pcs)]):
            self.assertRaises(AssertionError,w.merge,bad)
