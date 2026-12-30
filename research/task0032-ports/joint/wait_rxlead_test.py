from unittest import TestCase

from joint import wait_rxlead as lead


class Probe:
    def __init__(self):
        self.mem=bytearray([1])
        self.r,self.calls,self.return_stack,self.edges=[3],[4],[5],[6]
        self.cy=900
        self.enabled=True

    def flag(self,bit):
        return bit==7 and self.enabled

    def state(self):
        return self.mem[0],20,0,0,1,0,7

    def boundary(self,pc):
        return pc

    def vector(self,number):
        assert number==21
        self.mem[0]=0
        self.r.clear()
        self.calls.clear()
        self.return_stack.clear()
        self.edges.clear()
        self.cy=233


class Lead(TestCase):
    def test_only_memory_crosses(self):
        cpu=Probe()
        with lead.pulse(cpu) as events:
            self.assertEqual(cpu.boundary(0x312c6),0x312c6)
            self.assertEqual(events,[])
            self.assertEqual(cpu.boundary(0x312c8),0x312c8)
            self.assertRaises(AssertionError,cpu.boundary,0x312c8)
        self.assertEqual(events,[231])
        self.assertEqual(cpu.state(),(0,20,0,0,1,0,7))
        self.assertEqual(cpu.cy,900)
        self.assertEqual((cpu.r,cpu.calls,cpu.return_stack,cpu.edges),([3],[4],[5],[6]))
        self.assertNotIn('boundary',vars(cpu))

    def test_masked_or_empty(self):
        for enabled,pending in ((True,0),(False,1)):
            cpu=Probe()
            cpu.enabled=enabled
            cpu.mem[0]=pending
            with lead.pulse(cpu) as events:
                self.assertRaises(AssertionError,cpu.boundary,0x312c8)
                self.assertEqual(events,[])
