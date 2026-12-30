from unittest import TestCase

from joint import wait_rxrungrid as g


class RunGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(394,99,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122524,7850])
        self.assertEqual(g.calendar(19591898,19591898),([(31671,19591898,349)],[]))
        self.assertEqual(g.calendar(20394714,20394714),([(31867,20394714,336)],[]))
        self.assertRaises(AssertionError,g.core.seam,g.old,b[1:],o,g.BEGIN,g.END)
        self.assertRaises(AssertionError,g.core.seam,g.old,b,o[:-1],g.BEGIN,g.END)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual(len(rows),16)
        self.assertEqual([k for k,r in enumerate(rows,g.PACKET) if r[0]>339],[203,204,206,207,212])
        self.assertEqual([k for k,r in enumerate(rows,g.PACKET) if r[-1]>350],[207,212,215])
        self.assertEqual(rows[203-g.PACKET],[349,31672,350])
        self.assertEqual(rows[207-g.PACKET],[498,31776,578])
        self.assertEqual(rows[212-g.PACKET],[495,31904,575])
        self.assertEqual([r for r in g.pairs() if r[-1]>578],[(32000,20939482,8629,641)])

    def test_guards(self):
        until = g.END+g.t.B_MAX
        for base,target,left in ((7297562,54605,315),(7305242,54616,356)):
            record = g.checked(base,18093780,until,target)
            self.assertEqual(record['remaining'][-1],left)
            self.assertRaises(ValueError,g.checked,base,18093780,record['guard'],target)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
