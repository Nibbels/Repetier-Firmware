"""Reject shifted targets in changed code and changes in data or widths."""
from unittest import TestCase
from parallel.d import irq_current as check


class Irq(TestCase):
    def test_strict_cut(self):
        for d in (0,check.SHIFT):
            self.assertEqual(check.relocate(check.START-2,d),check.START-2)
            self.assertEqual(check.relocate(check.AFTER-d,d),check.AFTER)
            for p in (check.START,check.AFTER-d-2):
                self.assertRaises(ValueError,check.relocate,p,d)

    def test_call(self):
        def target(p):
            irq = {'target':lambda a:int(a,16)}
            return check.signature({6:(4,'call',hex(p))},6,irq,check.SHIFT)
        self.assertEqual(target(check.START),(4,'call',check.START))
        self.assertRaises(ValueError,target,check.START+2)
        self.assertEqual(target(check.AFTER-check.SHIFT),(4,'call',check.AFTER))

    def test_data(self):
        def data(w,arg):
            return check.signature({6:(w,'lds',arg)},6,{},check.SHIFT)
        baseline = data(4,'r22, 0x006e ; T')
        self.assertEqual(data(4,'r22, 0x006e'),baseline)
        self.assertNotEqual(data(4,'r22, 0x006f'),baseline)
        self.assertNotEqual(data(2,'r22, 0x006e'),baseline)
