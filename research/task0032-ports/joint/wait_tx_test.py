"""Model boundaries for the linked X44 UDRE replay. No archive required."""
from unittest import TestCase
from joint import wait_tx as t


class Nested(TestCase):
    def test_ring(self):
        for tail in range(64):
            for tx,data in t.DATA.items():
                head,mark = t.layout(tx,tail)
                self.assertEqual((head-tail)&63,len(data))
                if tx in (78,84):
                    self.assertEqual((mark-tail)&63,1 if tx==84 else 2)
                    self.assertEqual((head-mark)&63,4)
                else:
                    self.assertIsNone(mark)
        for args in ((81,0),(84,-1),(61,64)):
            self.assertRaises(ValueError,t.layout,*args)

    def test_marker(self):
        before = bytearray(0x2200)
        before[t.A:t.A+6] = bytes((0x20,0xb8,6,0,3,0))
        before[t.HEAD],before[t.TAIL],before[t.FLAGS] = 4,63,128
        before[t.RING+63] = 10
        after = before.copy()
        after[t.TAIL] = after[t.A] = after[t.FLAGS] = 0
        after[t.UDR] = 10
        sp = 0x2100
        writes = [(42,10)]
        after[sp-10] = 123
        t.effects(before,after,sp,84,writes)
        for a in (sp+1,sp-11,t.TAIL,t.HEAD,t.UDR,t.A,t.B,t.FLAGS,t.MARK,t.RING+63):
            wrong = after.copy()
            wrong[a] ^= 1
            self.assertRaises(AssertionError,t.effects,before,wrong,sp,84,writes)
        for events in ([],[(42,11)],[(41,10)],writes*2):
            self.assertRaises(AssertionError,t.effects,before,after,sp,84,events)
        self.assertRaises(AssertionError,t.effects,before,after,sp,78,writes)

    def test_empty(self):
        before = bytearray(0x2200)
        before[t.A:t.A+6] = bytes((0x20,0xb8,6,0,3,0))
        after = before.copy()
        after[t.B] = 0x98
        t.effects(before,after,0x2100,61,[])
        self.assertRaises(AssertionError,t.effects,before,before,0x2100,61,[])
        self.assertRaises(AssertionError,t.effects,before,after,0x2100,61,[(42,0)])
