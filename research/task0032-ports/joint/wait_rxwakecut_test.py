from unittest import TestCase

from joint import wait_rxwakecut as cut


class WakeCut(TestCase):
    def test_head(self):
        mem = bytearray(8704)
        mem[0x168b:0x1690] = bytes([0,0,20,29,9])
        mem[0x672:0x674] = bytes([7,7])
        mem[0x4f5] = 19
        slot = cut.wake.SLOT
        mem[slot:slot+8] = bytes.fromhex('8f00009e7a050000')
        mem[slot+16] = 4
        mem[slot+58:slot+65] = bytes.fromhex('03007a05000000')
        self.assertEqual(cut.read(mem),19)
        for i in (0x4d0,0x4f5,0x4f6,0x168b,0x168d,0x673,0x46a,0x4ff,0xa35,
                  slot+1,slot+3,slot+16,slot+58,slot+60):
            mem[i] ^= 2
            self.assertRaises(ValueError,cut.read,mem)
            mem[i] ^= 2
        self.assertRaises(ValueError,cut.sample,(),mem,bytes(32))

    def test_next(self):
        data = dict(published=dict(cut=77695,delta=[1402,0,0,4],direction=158,
                                   overflows=7355,slot=20,wake=7),counter=19)
        self.assertEqual(cut.finish(data)['earliestPost'],1975002)
        self.assertRaises(AssertionError,cut.finish,data|{'counter':20})
        self.assertRaises(AssertionError,cut.finish,data|{'published':{}})
