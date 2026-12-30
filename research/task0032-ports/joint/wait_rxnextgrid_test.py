from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxnextgrid as grid


class NextGrid(TestCase):
    def test_calendar(self):
        b,o = grid.coverage()
        self.assertEqual((len(b),len(o)),(198,50))
        self.assertEqual(b[0],(27172,1163994,270))
        self.assertEqual(b[-1],(27369,1970906,270))
        self.assertEqual(o[0],(7422,1163930,80))
        self.assertEqual(o[-1],(7471,1966746,80))
        self.assertEqual(grid.calendar(1176282,1176282),([(27175,1176282,336)],[]))
        self.assertEqual(grid.calendar(1975001),([],[]))
        self.assertEqual([x for x in o if x[2]>80],[(7459,1770138,85)])

    def test_classes(self):
        a,b = grid.cuts(27174),grid.cuts(27175)
        self.assertEqual(a-b,{0xe000})
        self.assertEqual(b-a,{0xdffe})
        self.assertIn(0xe2da,b)
        self.assertEqual(grid.cuts(27250)-grid.cuts(27187),{0xdf0e})
        self.assertEqual(grid.cuts(27187)-grid.cuts(27250),{0xdf0c})
        self.assertEqual(grid.cuts(27264)-grid.cuts(27360),{0xdf6e,0xdf80})
        self.assertEqual(grid.cuts(27265),grid.t.cuts(27009))
        with patch.object(grid.t.pub,'CHANNELS',(13,15,4)):
            self.assertRaises(AssertionError,grid.cuts,27232)

    def test_scope(self):
        for interval in ((1159999,1176282),(1176283,1176282),(1160000,1975002),(1160000.0,1975001)):
            self.assertRaises(ValueError,grid.calendar,*interval)
        for n in (27002,27370,27175.0,True):
            self.assertRaises(ValueError,grid.cuts,n)
        self.assertRaises(ValueError,grid.first.s.load,'FIRSTGRID',b'wrong',grid.PIN)
