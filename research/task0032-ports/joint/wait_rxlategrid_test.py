from unittest import TestCase

from joint import wait_rxlategrid as g


class LateGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage(7297562)
        self.assertEqual((len(b),len(o)),(394,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122996,7850])
        self.assertEqual(g.calendar(6779610,6779610),([(28543,6779610,349)],[]))
        self.assertEqual(g.calendar(7582426,7582426),([(28739,7582426,336)],[]))
        self.assertEqual(g.END+1,8381146)

    def test_first_publication(self):
        previous = 7176922+g.t.B_MAX
        self.assertRaises(ValueError,g.coverage,previous)
        self.assertRaises(ValueError,g.coverage,7307994)
        self.assertEqual(g.coverage(previous+1),g.coverage(7307993))
        self.assertEqual(g.calendar(7307930,7307994),([(28672,7307994,633)],[(7797,7307930,80)]))
        self.assertEqual([x for x in g.pairs() if x[-1]>578],
                         [(28672,7307994,7797,713),(28704,7439066,7805,584)])

    def test_packets(self):
        rows = g.windows()
        self.assertEqual([k for k,r in enumerate(rows,77) if r[0]>339],[83,85,89])
        self.assertEqual([k for k,r in enumerate(rows,77) if r[-1]>350],[85,89])
        self.assertEqual(rows[6],[345,28744,350])
        self.assertEqual(g.old.windows()[0],[339,28152,365])
        self.assertEqual(g.base.LAST,27760)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.BEGIN,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.old.prior.base.load,name,b'{}\n',pin)
