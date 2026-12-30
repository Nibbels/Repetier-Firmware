from unittest import TestCase

from joint import wait_rxpostgrid as g


class PostGrid(TestCase):
    def test_inclusive(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o)),(395,99))
        self.assertEqual(g.calendar(end=g.prior.END),g.prior.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.prior.END+1)],
                         [122524,7770])
        self.assertEqual(g.prior.prior.LAST,27760)
        self.assertRaises(ValueError,g.prior.prior.price,28152)

    def test_n66(self):
        self.assertEqual(g.calendar(5178010,5178074),([(28152,5178074,280)],[(7667,5178010,85)]))
        self.assertEqual(g.calendar(5178011,5178073),([],[]))
        b,o = g.calendar(g.TIMES[0]-2109,g.TIMES[0]+21*640+1246)
        self.assertEqual([i for i,f,t in b],[28152,28153,28154,28155])
        self.assertEqual([t for i,f,t in b],[280,270,339,339])
        self.assertEqual(o,[(7667,5178010,85)])
        self.assertEqual([g.TIMES[0]-q[1] for q in (o[0],b[0])],[323,259])

    def test_remainder(self):
        rows = g.windows()
        self.assertEqual(rows[:4],[[339,28152,365],[495,28192,575],[339,28228,350],[339,28260,350]])
        self.assertEqual([k for k,w in enumerate(rows,66) if w[2]>365],[67,70,75])
        self.assertEqual(g.calendar(5980890,5980890),([(28348,5980890,267)],[]))
        self.assertEqual(g.END+1,6779610)
        self.assertLess(g.TIMES[-1]+21*640+1919,g.END+1)

    def test_adc(self):
        b,o = g.table()
        self.assertEqual([i for i,f,t in o if t==85],[7667,7709,7750])
        self.assertEqual([c for n,f,i,c in g.pairs() if n%32==0],
                         [573,575,578,575,573,583,575,575,576,575,575,578])
        self.assertEqual([r for r in g.pairs() if r[-1]>578],[(28320,5866202,7709,583)])
        self.assertEqual(max(t for i,f,j,t in g.pairs() if i%32),418)

    def test_scope(self):
        for args in ((g.BEGIN-1,g.END),(g.BEGIN,g.END+1),(g.END,g.BEGIN),(float(g.BEGIN),g.END)):
            self.assertRaises(ValueError,g.calendar,*args)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.prior.base.load,name,b'{}\n',pin)
