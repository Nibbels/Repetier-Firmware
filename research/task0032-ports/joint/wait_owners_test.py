"""Access checks for direct SRAM, I/O, frame, and nested alias cases."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_owners as w


class Owners(TestCase):
    def test_offsets(self):
        regs = {a:(2,op,arg) for a,(op,arg) in enumerate((
            ('out','0x15, r1'),('sbi','0x15, 2'),('cbi','0x15, 2'),('in','r0, 0x15'),
            ('sbic','0x15, 2'),('sbis','0x15, 2'),('lds','r19, 0x168f ; count'),
            ('sts','0x0a39, r24'),('sts','0x0a43, r1'),('out','0x3f, r0')))}
        r,s = w.accesses(regs,regs)
        self.assertEqual(r,{3:53,4:53,5:53,6:w.COUNT})
        self.assertEqual(s,{0:53,1:53,2:53,7:w.RELAX,8:0xa43})

    def test_no_alias_guess(self):
        for op in ('ldd','st','std','ld','xch','lac','lat','las'):
            with self.assertRaises(AssertionError):
                w.accesses({12:(2,op,'')},[12])

    def test_drain_and_slot_are_protected(self):
        for a in range(0xa35,0xa46):
            self.assertIn(a,w.WATCH)
        for a in range(0xc63,0x1690):
            self.assertIn(a,w.WATCH)
        self.assertTrue(w.E.isdisjoint(w.QUEUE))

    def test_nested_write(self):
        for addr in [0x6e,0xa35,0xa37,0xa39,0xa43,0x168b,0x168e,0x168f]:
            code = bytes.fromhex('1092')+addr.to_bytes(2,'little')
            with patch.object(w,'VECTORS',(22,)),patch.object(w.objects.irq,'audit',
                    return_value=(0,{0},0,0,set())),patch.object(w.objects,'walk',return_value={}):
                with self.assertRaises(AssertionError):
                    w.nested(code)

    def test_rx_alias(self):
        with patch.object(w,'VECTORS',(25,)),patch.object(w.objects.irq,'audit',
                return_value=(0,set(),0,0,{0x29fca})),patch.object(w.objects,'walk',
                return_value={0x29fca:{0xa35}}):
            with self.assertRaises(AssertionError):
                w.nested(b'')

    def test_images(self):
        with self.assertRaises(ValueError):
            w.check('.',1,2,3)
