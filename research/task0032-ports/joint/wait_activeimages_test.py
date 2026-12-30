"""Static transfer boundary checks. No CI archives needed."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activeimages as w


class Images(TestCase):
    def test_intermediate_cost(self):
        # The same final targets and the same total number of stubs
        # can still charge different slots. Compare in order.
        code = bytearray(0x5094)
        code[0x5092:0x5094] = (0x102//2).to_bytes(2,'little')
        def jump(p,addr):
            code[p:p+2] = (0x940c+(addr>>17)).to_bytes(2,'little')
            code[p+2:p+4] = ((addr//2)&65535).to_bytes(2,'little')
        jump(0x102,0x3b2ec)
        jump(0x106,0x9000)
        row = [0x106]*75+[0x9000]*194
        a = w.routes(code,{32:row})
        b = w.routes(code,{32:row[::-1]})
        self.assertEqual([x for x,_ in a],[x for x,_ in b])
        self.assertNotEqual(a,b)
        self.assertRaises(AssertionError,w.routes,code,{32:row[1:]})
        jump(0x102,0x3b2ee)
        self.assertRaises(AssertionError,w.routes,code,{32:row})

    def test_ram(self):
        image = SimpleNamespace(symbols=dict(__data_load_start=w.TEXT,__data_load_end=w.END,
                      __data_start=0x800200,__data_end=0x8004a8,__bss_start=0x8004a8,
                      __bss_end=0x8017d5,_end=0x8017da),flash=bytearray(w.END),initial=bytearray(0x2200))
        image.symbols['.noinit'] = 0x8017d5
        image.flash[0x50be:0x50e8] = bytes.fromhex(
            '27e1a8eab4e001c01d92a53db207e1f714e0a0e0b2e0e4e1f6ec03e00bbf02c007900d92a83ab107d9f7')
        self.assertEqual(w.ram(image),(680,4909))
        image.initial[0x17d5] = 1  # retained, outside the zero fill
        self.assertEqual(w.ram(image),(680,4909))
        for p in (0x200,0x4a7,0x4a8,0x17d4):
            image.initial[p] = 1
            self.assertRaises(AssertionError,w.ram,image)
            image.initial[p] = 0
        image.symbols['__bss_end'] += 1
        self.assertRaises(AssertionError,w.ram,image)

    def test_date(self):
        def view(day):
            img = SimpleNamespace(symbols={'Com::tFirmware':0x1164},sizes={'Com::tFirmware':188},
                                  initial=bytes(0x2200),flash=bytearray(262144))
            img.flash[0x118c:0x1197] = day
            return img
        old,new = view(b'Dec 27 2026'),view(b'Dec 28 2026')
        def exact(a,b):
            self.assertEqual(a,b)
            return [0,0,0]
        with patch.object(w.fg.flash,'compare',exact):
            self.assertEqual(w.delta(old,new,2),[0,0,0,1])
            self.assertEqual(new.flash[0x1191],ord('8'))
            self.assertRaises(AssertionError,w.delta,old,new,0)
            self.assertRaises(AssertionError,w.delta,old,view(b'Dec 29 2026'),2)

    def test_arguments(self):
        for n in (0,1,2,3,5):
            self.assertRaises(ValueError,w.check,[None]*n)
