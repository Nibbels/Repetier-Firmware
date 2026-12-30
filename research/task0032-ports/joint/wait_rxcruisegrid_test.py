from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxcruisegrid as grid


class CruiseGrid(TestCase):
    def test_overlap(self):
        b,o = grid.coverage()
        self.assertEqual((len(b),len(o)),(393,99))
        self.assertEqual(grid.calendar(end=grid.prior.END),grid.prior.calendar(grid.BEGIN))
        self.assertEqual(grid.calendar(grid.BEGIN,grid.BEGIN),([],[o[0]]))
        self.assertEqual(b[0],(27368,1966810,270))
        self.assertEqual(b[-1],(27760,3572442,270))
        self.assertEqual(o[0],(7471,1966746,80))
        self.assertEqual(o[-1],(7569,3572378,80))
        self.assertEqual(grid.calendar(grid.END),([],[]))
        self.assertEqual([sum(c for _,_,c in seq) for seq in grid.calendar(grid.prior.END+1)],
                         [122661,7850])

    def test_ticks(self):
        self.assertEqual(grid.calendar(1975002,1975002),([(27370,1975002,349)],[]))
        self.assertEqual(grid.calendar(2777818,2777818),([(27566,2777818,336)],[]))
        self.assertEqual(grid.cuts(27370)-grid.cuts(27371),{0xe2d8})
        self.assertEqual(grid.cuts(27371)-grid.cuts(27370),{0xe2da})
        self.assertEqual(grid.cuts(27566)-grid.cuts(27567),{0xdffe})
        self.assertEqual(grid.cuts(27567)-grid.cuts(27566),{0xe000})

    def test_pairs(self):
        b,o = grid.calendar(2327194,2327258)
        self.assertEqual(b,[(27456,2327258,504)])
        self.assertEqual(o,[(7493,2327194,80)])
        self.assertEqual(grid.cuts(27456)-grid.cuts(27552),{0xe012})
        self.assertEqual(grid.cuts(27552)-grid.cuts(27456),{0xe010})
        rows = grid.pairs()
        self.assertEqual([r for r in rows if r[-1]>578],[(27456,2327258,7493,584)])
        self.assertEqual([r for r in rows if r[0]%32 and r[-1]>400],[(27500,2507482,7504,418)])
        self.assertEqual([r for r in rows if r[2] in (7500,7542)],
                         [(27484,2441946,7500,355),(27652,3130074,7542,355)])
        self.assertEqual([v for n,f,i,v in rows if not n%32],
                         [573,575,584,575,573,578,575,575,576,575,575,578])

    def test_scope(self):
        for interval in ((1966745,1966746),(3576537,3576538),(2_000_001,2_000_000),(1966746.0,3576537)):
            self.assertRaises(ValueError,grid.calendar,*interval)
        for n in (27367,27761,27370.0,True):
            self.assertRaises(ValueError,grid.price,n)
        for n in (27171,27761,27370.0,True):
            self.assertRaises(ValueError,grid.cuts,n)
        with patch.object(grid.t.pub,'CHANNELS',(5,15,12)):
            self.assertRaises(AssertionError,grid.cuts,27456)
        self.assertRaises(ValueError,grid.prior.first.s.load,'NEXTGRID',b'wrong',grid.PIN)
