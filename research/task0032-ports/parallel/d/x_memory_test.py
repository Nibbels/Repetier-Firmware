"""X44 memory binding controls. No CI inputs required for the small tests."""
import unittest

from parallel.d import x_memory as m


class Owners(unittest.TestCase):
    def test_move_per_owner(self):
        a = m.Owners([(0x7ec,4,'duty.lto_priv.739'),(0xa35,17,'E')])
        b = m.Owners([(0x7fa,4,'duty.lto_priv.732'),(0xa3d,17,'E')])
        self.assertEqual(a.translate(0x7ed,b),0x7fb)
        self.assertEqual(a.translate(0xa45,b),0xa4d)
        for pc in (0x7eb,0x7f0,0xa46):
            with self.assertRaises(ValueError):
                a.translate(pc,b)

    def test_alias_or_ambiguity(self):
        a = m.Owners([(10,8,'f [clone .lto_priv.1]'),(10,8,'f [clone .lto_priv.2]')])
        self.assertEqual(a.owner(12),(10,8,'f [clone .lto_priv]'))
        for rows in ([(20,9,'f [clone .lto_priv.3]')],
                     [(20,8,'f [clone .isra.3]')],
                     [(20,8,'f [clone .lto_priv.3]'),(30,8,'f [clone .lto_priv.4]')],
                     [(20,8,'f [clone .lto_priv.3]'),(22,1,'other')]):
            with self.assertRaises(ValueError):
                a.translate(12,m.Owners(rows))

    def test_reused_address(self):
        a = m.Owners([(10,8,'E')])
        b = m.Owners([(10,8,'Z')])
        with self.assertRaises(ValueError):
            a.translate(13,b)

    def test_indirect_targets(self):
        # Z loaded by LDI or indexed by SUBI/SBCI. Include a carry into r31.
        self.assertEqual(m.immediate(0xeeec,0xe0f7,True),0x7ec)
        self.assertEqual(m.immediate(0x51e4,0x4ff8,False),0x7ec)
        self.assertEqual(m.immediate(0xe0e0,0xe0f8,True),0x800)
        for low,high,load in ((0xeeec,0xe0e7,True),(0xeeec,0xe0f7,False),
                              (0x51e4,0x5ff8,False)):
            with self.assertRaises(ValueError):
                m.immediate(low,high,load)

    def test_io_data_space(self):
        for op,args,addr in (('in','r18, 0x26',0x46),('out','0x15, r24',0x35),
                             ('sbi','0x11, 0',0x31),('sbic','0x18, 0',0x38),
                             ('lds','r22, 0x006e',0x6e),('sts','0x006e, r19',0x6e)):
            self.assertEqual(m.address(op,args),addr)
