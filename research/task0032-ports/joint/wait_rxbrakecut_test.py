from unittest import TestCase
import struct

from joint import wait_rxbrakecut as b, wait_rxcruisecut_test as early


def memory():
    m = early.memory()
    m[0x168b:0x1690] = bytes.fromhex('7711140b1f')
    m[0x4f5] = 54
    struct.pack_into('<I',m,b.cut.wake.SLOT+60,139)
    struct.pack_into('<I',m,0x694,556)
    struct.pack_into('<III',m,0x6a3,64059489,489,8003)
    struct.pack_into('<I',m,0x221,1996)
    return m


class BrakeCut(TestCase):
    def test_motion_and_e0(self):
        m = memory()
        slot = b.cut.wake.SLOT
        record = b.read(m)
        self.assertEqual((record['steps'],record['remaining'],record['exitRate']),(1263,139,987))
        self.assertEqual((record['energy'],record['period']),(64059489,1996))
        self.assertEqual(record['cut']['samples'],0)
        self.assertTrue(record['off'])
        for i in [slot,slot+56,slot+60,0x6e,0x221,0x277,0x2c4,0x2c8,0x346,0x356,
                  0x42b,0x431,0x4d0,0x4d1,0x4f5,0x4f6,0x672,0x694,0x6a3,0x6a7,
                  0x6ab,0x809,0x89a,0xa45,0xa66,0x168b,0x168f]:
            with self.subTest(address=hex(i)):
                m[i] ^= 1
                self.assertRaises(ValueError,b.read,m)
                m[i] ^= 1
        self.assertIs(b.cut.descriptor,b.ORIGINAL)
        self.assertRaises(ValueError,b.cut.descriptor,1263)

    def test_binding(self):
        self.assertEqual(b.points(),b.later.points()|{3798920:b.sample})
        self.assertRaises(ValueError,b.sample,b.META,memory(),bytes(32))
        self.assertRaises(ValueError,b.sample,(),memory(),bytes(32))
        for k in (986,1052,1262,1263.0,1264):
            self.assertRaises(ValueError,b.descriptor,k)

    def test_same_foreground_conditions(self):
        row = b.cut.read(early.memory())
        self.assertEqual(b.read(memory())['cut'],row|dict(at=b.AT,memory=b.PIN))
        self.assertEqual(b.brake.END,b.fg.schedule(row)['end']+391*4096)
        self.assertEqual(tuple(c+6 for c in b.fg.CURVE),(176,177,179,181,183,185,209))

    def test_feature_limit(self):
        self.assertLess(b.cut.date(27815),b.AT)
        self.assertGreater(b.cut.date(27816),b.AT)
        self.assertEqual(b.fg.first.stop.bound(54,141),195)
        self.assertRaises(ValueError,b.fg.first.stop.bound,54,142)
        self.assertEqual([b.cut.date(i) for i in (27957,28152)],[4379354,5178074])
        self.assertEqual(b.brake.END,4379353)
