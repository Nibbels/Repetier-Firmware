"""Reconstruct prior B, O and RX by counting back from every phase."""
from itertools import product
import unittest

from joint import step_third_clock as t


class ThirdClock(unittest.TestCase):
    def test_histories(self):
        for (rx,age),top in product((*t.peers.wire.AGES,(386,1523),(387,1523),(0,0)),
                                    (None,312,313,929,930)):
            mask = t.histories(rx,age,top=top)
            for phase in range(1,16385):
                b = (phase+63)%4096+1
                q = ((b-64-phase)//4096-1)%4
                cost = (728,837,797,797)[q]
                before = 4096-b
                with_b = (233<=before<=cost+2+(85 if q==0 else 82)+min(age,312)
                          and (top is None or top<313))
                without_b = (q==0 and rx>=387 and 485<=before<=age+105
                             and (top is None or top<930))
                parent = min(phase,b)>=1532 and 233<=before<=age+cost+84
                self.assertEqual(bool(mask >> (phase-1)&1),parent and (with_b or without_b))
            self.assertFalse(mask & ~t.g.COMMON)
            self.assertFalse(mask & t.s.phase.visible(2,2467))

    def test_top(self):
        for args,n,m in zip(t.peers.wire.AGES,(4319,4002),(1144,827),strict=True):
            for top in (312,313,929,930):
                self.assertEqual(t.unresolved(*args,z_age=-1,top=top).bit_count(),n)
                self.assertEqual(t.unresolved(*args,z_age=0,top=top).bit_count(),
                                 n if top<=312 else m if top<=929 else 0)
        self.assertRaises(AssertionError,t.histories,968,1207)
        self.assertRaises(AssertionError,t.histories,0,1524,top=930)
        self.assertRaises(AssertionError,t.histories,0,0,top=65536)

    def test_a(self):
        self.assertEqual(t.at_step(74),(62,249))
        self.assertEqual(t.at_step(84),(62,259))
        self.assertRaises(AssertionError,t.at_step,60)
        self.assertRaises(AssertionError,t.at_step,85)


if __name__=='__main__':
    unittest.main()
