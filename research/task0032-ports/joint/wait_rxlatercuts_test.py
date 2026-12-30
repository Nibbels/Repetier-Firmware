from unittest import TestCase
import struct

from joint import wait_rxlatercuts as s, wait_rxcruisecut_test as early


class LaterCuts(TestCase):
    def test_positions(self):
        for k,q,phase,energy,root,period in [(705,'771114071b',1386,223173721,14939,1072),
                                          (986,'771114091d',262,190687269,13808,1159)]:
            m = early.memory()
            m[0x168b:0x1690] = bytes.fromhex(q)
            b = s.cut.wake.SLOT
            struct.pack_into('<I',m,b+60,1402-k)
            struct.pack_into('<I',m,0x694,phase)
            struct.pack_into('<I',m,0x221,period)
            struct.pack_into('<III',m,0x6a3,energy,489,root)
            self.assertEqual(s.profile(m,k,bytes.fromhex(q))['remaining'],1402-k)
            for i in (0x221,0x6a3,0x6ab,0x694,0x6e,b+56,b+60):
                m[i] ^= 1
                self.assertRaises(ValueError,s.profile,m,k,bytes.fromhex(q))
                m[i] ^= 1

    def test_unknown(self):
        for t in (s.cut.AT,*s.ROWS):
            self.assertRaises(ValueError,s.sample,(s.v.C+t,),bytes(8704),bytes(32))
        self.assertEqual(len(s.points()),5)
