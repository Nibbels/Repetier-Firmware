from unittest import TestCase

from joint import wait_rxflowgrid as g


class FlowGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(393,99,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122886,7850])
        self.assertEqual(g.calendar(21193434,21193434),([(32062,21193434,414)],[]))
        self.assertEqual(g.calendar(21996250,21996250),([(32258,21996250,336)],[]))
        self.assertRaises(AssertionError,g.core.seam,g.old,b[1:],o,g.BEGIN,g.END)
        self.assertRaises(AssertionError,g.core.seam,g.old,b,o[:-1],g.BEGIN,g.END)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual(len(rows),16)
        self.assertEqual([k for k,r in enumerate(rows,g.PACKET) if r[0]>339],[222,227])
        self.assertEqual([k for k,r in enumerate(rows,g.PACKET) if r[-1]>350],[221,222,227,228])
        self.assertEqual(rows[222-g.PACKET],[498,32160,578])
        self.assertEqual(rows[227-g.PACKET],[495,32288,575])
        self.assertEqual(rows[228-g.PACKET],[339,32312,415])
        self.assertEqual([r for r in g.pairs() if r[-1]>578],[(32320,22250202,8709,580),(32448,22774490,8741,584)])

    def test_guards(self):
        until = g.END+g.t.B_MAX
        for base,target,left in ((7297562,60611,65),(7305242,60618,102)):
            record = g.checked(base,19714126,until,target)
            self.assertEqual(record['remaining'][-1],left)
            self.assertRaises(ValueError,g.checked,base,19714126,record['guard'],target)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
