from unittest import TestCase

from joint import wait_rxbrakegrid as grid


class BrakeGrid(TestCase):
    def test_overlap(self):
        b,o = grid.coverage()
        self.assertEqual((len(b),len(o)),(392,99))
        self.assertEqual(grid.calendar(end=grid.prior.END),grid.prior.calendar(grid.BEGIN))
        self.assertEqual(grid.calendar(5178010),([],[(7667,5178010,85)]))
        self.assertEqual([sum(c for _,_,c in seq) for seq in grid.calendar(grid.prior.END+1)],
                         [122593,7855])
        self.assertEqual(grid.prior.LAST,27760)
        self.assertRaises(ValueError,grid.prior.price,27761)

    def test_n50(self):
        b,o = grid.calendar(3621594,3637978)
        self.assertEqual([n for n,_,_ in b],list(range(27772,27777)))
        self.assertEqual([c for _,_,c in b],[270,270,339,339,493])
        self.assertEqual(o,[(7573,3637914,80)])
        self.assertEqual(grid.calendar(3642074,3642074),([(27777,3642074,379)],[]))

    def test_coincident(self):
        self.assertEqual(grid.calendar(3576538,3576538),([(27761,3576538,280)],[]))
        self.assertEqual(grid.calendar(4379354,4379354),([(27957,4379354,267)],[]))
        self.assertEqual(grid.calendar(4555418,4555482),([(28000,4555482,563)],[(7629,4555418,80)]))
        rows = grid.pairs()
        self.assertEqual([r for r in rows if r[-1]>578],[(28000,4555482,7629,643)])
        self.assertEqual([r for r in rows if r[0]%32 and r[-1]>400],[(27812,3785434,7582,415)])
        self.assertEqual([c for n,f,i,c in rows if not n%32],
                         [573,575,578,575,573,578,575,643,576,575,575,578])

    def test_limits(self):
        for args in ((3572377,3572378),(5178073,5178074),(4_000_001,4_000_000),(3572378.0,5178073)):
            self.assertRaises(ValueError,grid.calendar,*args)
        for name,pin in (('CRUISEGRID',grid.PIN),('CRUISELEASE',grid.LEASE)):
            self.assertRaises(ValueError,grid.base.load,name,b'{}\n',pin)
