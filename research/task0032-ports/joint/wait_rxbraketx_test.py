from unittest import TestCase

from joint import wait_rxbraketx as tx


class BrakeTx(TestCase):
    def test_deadline(self):
        self.assertEqual(tx.STOP-tx.BEGIN,381405)
        self.assertEqual(tx.budget(tx.STOP-tx.BEGIN),
                         dict(duration=381405,writes=598,published=661,byPublication=1261,
                              full=599,empty=599,tx=1198,clocks=86855))

    def test_partial_frame_and_last_selection(self):
        for k in (0,1,2,594,595,596):
            for d in (0,1,639):
                b = tx.budget(640*k+d)
                self.assertEqual(b['writes'],k+3)
                self.assertEqual(b['full'],k+4)
                self.assertEqual(b['empty'],k+4)
                self.assertEqual(b['byPublication']-b['tx'],63)
                self.assertEqual(b['clocks'],(84+61)*(k+4))

    def test_ring(self):
        self.assertEqual(tx.closure(),dict(histories=43680,withoutWrite=127))
        self.assertEqual(tx.DIRECT[0xc1],{0x29f18,0x2a040,0x2a0c8,0x35aa2})
        self.assertEqual(tx.INDIRECT,{0x2a0d2,0x2a10a})

    def test_limits(self):
        for t in (None,False,-1,639.0):
            self.assertRaises(ValueError,tx.budget,t)
        self.assertRaises(ValueError,tx.base.load,'LATERCUTS',b'{}\n',tx.PIN)
