from unittest import TestCase
from unittest.mock import patch
import struct

from joint import wait_rxjoinz as n, wait_rxjoincut_test as start


class JoinZ(TestCase):
    def test_motion(self):
        slot = n.j.join.N16
        self.assertEqual(n.geometry(slot),(30,61))
        for i in (0,3,4,8,12,16,60,64):
            changed = bytearray(slot)
            changed[i] ^= 32 if i==0 else 1
            self.assertRaises(ValueError,n.geometry,changed)
        self.assertRaises(ValueError,n.geometry,n.j.join.N17)
        with patch.object(n.z.job.local,'targets',return_value=(0,1)):
            self.assertRaises(AssertionError,n.geometry,slot)
        with patch.object(n.z.job,'heights',return_value=[0]*31+[1]):
            self.assertRaises(AssertionError,n.geometry,slot)

    def test_initial(self):
        m = start.memory()
        struct.pack_into('<ii',m,0x45e,256,256)
        self.assertEqual(n.fields(m),dict(x=30,y=0,z=256,correction=0,scale=0,cache=0))
        for i in [0x346,0x352,0x356,0x45e,0x462,0x466,0x46a,0x46e,0x790,0x7da,
                  0x7de,0xa46,0xa4a,0xa4e,0xa52,0xa66]:
            m[i] ^= 1
            self.assertRaises(ValueError,n.fields,m)
            m[i] ^= 1
        self.assertRaises(ValueError,n.initial,())

    def test_reject_other_proof(self):
        for name,pin in [('FIRSTSCALE',n.SCALE),('JOINCUT',n.CUT)]:
            self.assertRaises(ValueError,n.proof.load,name,b'',pin)
