from unittest import TestCase

from joint import wait_rxwakeup as w


class Wake(TestCase):
    def setUp(self):
        mem = self.mem = bytearray(8704)
        mem[0x168b:0x1690] = bytes.fromhex('0000111504')
        mem[0x672:0x674] = b'\x07\x07'
        mem[0x89a:0x89c] = b'\xa1\x02'
        mem[0x4a8:0x4ad] = bytes.fromhex('416b1d0000')
        at = w.SLOT
        mem[at:at+8] = bytes.fromhex('8d00009e7a050000')
        mem[at+16] = 4
        mem[at+58:at+65] = bytes.fromhex('03007a05000000')

    def test_published(self):
        self.assertEqual(w.read(self.mem)['delta'],[1402,0,0,4])
        for a in (0x168b,0x168d,0x168e,0x168f,0x672,0x673,0x89a,0x2a1,
                  0x4a8,0x4a9,0xa36,0x46e,0xaa2,*(w.SLOT+j for j in (1,3,4,16,58,60,64))):
            self.mem[a] ^= 128
            self.assertRaises(ValueError,w.read,self.mem)
            self.mem[a] ^= 128
        self.mem[0x6e] = 2
        self.assertRaises(ValueError,w.read,self.mem)

    def test_fraction(self):
        elapsed,fraction = 0,0
        for n in range(7408):
            self.assertEqual(w.clock(n),(elapsed,fraction))
            elapsed += 1
            fraction += 3
            if fraction>=125:
                elapsed += 1
                fraction -= 125
        for n in (False,-1,1.5):
            self.assertRaises(ValueError,w.clock,n)

    def test_gate(self):
        row = w.horizon()
        self.assertEqual(row['earliestReady'],901786)
        self.assertEqual(row['previous'],[885402,26])
        self.assertLess(471154+215*2001,row['earliestReady'])
        self.assertRaises(ValueError,w.run,None,None,b'unbound')
