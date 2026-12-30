from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxwakez as z


class WakeZ(TestCase):
    def test_entry_gate(self):
        # Exhaust the join byte at the input validator of the pinned cut.
        mem = bytearray(8704)
        mem[0x168b:0x1690] = bytes.fromhex('0000111504')
        mem[0x672:0x674] = b'\x07\x07'
        mem[0x89a:0x89c] = b'\xa1\x02'
        mem[0x4a8:0x4ad] = bytes.fromhex('416b1d0000')
        at = z.wake.SLOT
        mem[at:at+8] = bytes.fromhex('8d00009e7a050000')
        mem[at+16] = 4
        mem[at+58:at+65] = bytes.fromhex('03007a05000000')
        for join in range(256):
            mem[at] = join
            if join==z.JOIN:
                self.assertEqual(z.wake.read(mem)['slot'],20)
            else:
                self.assertRaises(ValueError,z.wake.read,mem)
        self.assertRaises(ValueError,z.run,None,None,b'unbound')

    def test_geometry(self):
        delta = [1402,0,0,4]
        self.assertEqual(z.geometry(0x8d,delta),1403)
        self.assertRaises(ValueError,z.geometry,0xad,delta)
        self.assertRaises(ValueError,z.geometry,0x8d,[1402,0,1,4])
        with patch.object(z.job.local,'targets',return_value=(0,1)):
            self.assertRaises(AssertionError,z.geometry,0x8d,delta)
