"""X44 #2995, guard the two UDRE selections and phase equation."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from joint import wait_train as a

t = a.t


class Train(TestCase):
    def test_schedule(self):
        for name,own in a.OWN.items():
            for tail in range(64):
                self.assertEqual(a.plan(name,0,tail),(0,None))
                for tx,prior in ((61,74),(74,74),(78,78),(84,78)):
                    self.assertEqual(a.plan(name,tx,tail),(prior,own+prior-640))
        for args in (('steady',84,0),('negative',80,0),('positive',74,64)):
            self.assertRaises(ValueError,a.plan,*args)
        for impossible in (566,731):
            with patch.dict(a.OWN,negative=impossible):
                self.assertRaises(AssertionError,a.plan,'negative',61,0)

    def test_earlier_byte(self):
        cpu = a.Train(SimpleNamespace(initial=bytearray(0x2200)))
        for tail in (0,1,63):
            for tx in a.PREFIX:
                cpu.uart(tx,tail)
                first,second = a.PREFIX[tx]
                self.assertEqual(cpu.get(t.UDR),first)
                self.assertEqual(cpu.get(t.TAIL),(tail-1)&63)
                self.assertEqual(cpu.get(t.RING+cpu.get(t.TAIL)),second)
                self.assertEqual((cpu.get(t.HEAD)-cpu.get(t.TAIL))&63,1+len(t.DATA[tx]))
                self.assertEqual(cpu.get(0x524,2)&63,cpu.get(t.HEAD))

    def test_transfer(self):
        cpu = a.Train(SimpleNamespace(initial=bytearray(0x2200)))
        cpu.tx,cpu.first_shift,cpu.second_tail = 84,34,0
        cpu.prior_writes = [(42,13)]
        cpu.put(t.UDR,13)
        for now in (673,675):
            cpu.cy = now
            self.assertRaises(AssertionError,cpu.select_tx)
        cpu.cy = 674
        for wrong in ([],[(42,10)],[(43,13)]):
            with patch.object(cpu,'prior_writes',wrong):
                self.assertRaises(AssertionError,cpu.select_tx)
        cpu.put(t.TAIL,63)
        self.assertRaises(AssertionError,cpu.select_tx)
        cpu.put(t.TAIL,0)
        cpu.select_tx()
        self.assertEqual(cpu.get(t.A),t.READY)
        self.assertRaises(AssertionError,cpu.select_tx)
