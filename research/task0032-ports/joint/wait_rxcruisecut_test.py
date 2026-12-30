from unittest import TestCase
import struct

from joint import wait_rxcruisecut as c


def memory():
    m = bytearray(8704)
    m[0x168b:0x1690] = bytes.fromhex('7711140519')
    m[0x672:0x674] = b'\x0f\x0f'
    m[c.wake.SLOT:c.wake.SLOT+65] = c.descriptor(457)
    struct.pack_into('<IHI',m,0x792,974169,14939,1402)
    m[0x6e] = 5
    m[0xa35:0xa46] = c.MASKED
    m[0x42b] = 128
    m[0x4f5] = 66
    m[0x89a:0x89c] = b'\xa1\x02'
    struct.pack_into('<ff',m,0x2c4,190,210)
    struct.pack_into('<I',m,0x694,976)
    struct.pack_into('<I',m,0x221,1107)
    struct.pack_into('<III',m,0x6a3,209370120,489,14469)
    struct.pack_into('<f',m,0x352,1.0)
    return m


class CruiseCut(TestCase):
    def test_addressed_values(self):
        m = memory()
        self.assertEqual(c.read(m)['samples'],0)
        for i in [0x6e,0x221,0x277,0x2c4,0x2cb,0x346,0x356,0x42b,0x431,0x46a,
                  0x4d0,0x4d1,0x4f5,0x4f6,0x502,0x672,0x694,0x6a3,0x6ab,0x792,0x796,0x798,0x7da,
                  0x809,0x89b,0xa35,0xa42,0xa45,0xa66,0x168c,0x168f,c.wake.SLOT+60]:
            m[i] ^= 2
            self.assertRaises(ValueError,c.read,m)
            m[i] ^= 2

    def test_binding(self):
        self.assertRaises(ValueError,c.sample,c.META,memory(),bytes(32))
        self.assertRaises(ValueError,c.sample,(),memory(),bytes(32))
        for k in (350,1052,457.0):
            self.assertRaises(ValueError,c.descriptor,k)

    def test_flags(self):
        self.assertEqual(c.date(27436),2245338)
        self.assertLess(c.date(27436),c.AT)
        self.assertGreater(c.date(27437),c.AT)
        self.assertEqual([c.date(n) for n in (27566,27761)],[2777818,3576538])
