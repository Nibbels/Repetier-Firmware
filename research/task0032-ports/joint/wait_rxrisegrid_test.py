from unittest import TestCase

from joint import wait_rxrisegrid as g


class RiseGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(395,99,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122524,7775])
        self.assertEqual(g.calendar(17990362,17990362),([(31280,17990362,280)],[]))
        self.assertEqual(g.calendar(18793178,18793178),([(31476,18793178,267)],[]))
        self.assertRaises(AssertionError,g.core.seam,g.old,b[1:],o,g.BEGIN,g.END)
        self.assertRaises(AssertionError,g.core.seam,g.old,b,o[:-1],g.BEGIN,g.END)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual(len(rows),15)
        self.assertEqual([k for k,r in enumerate(rows,g.PACKET) if r[0]>339],[194,196,197,202])
        self.assertEqual([k for k,r in enumerate(rows,g.PACKET) if r[-1]>350],[188,189,191,196,197,202])
        self.assertEqual(rows[188-g.PACKET],[339,31280,360])
        self.assertEqual(rows[197-g.PACKET],[495,31520,575])
        self.assertEqual([r for r in g.pairs() if r[-1]>578],[])

    def test_guards(self):
        until = g.END+g.t.B_MAX
        for base,target,left in ((7297562,48087,53),(7305242,48106,102)):
            record = g.checked(base,16482514,until,target)
            self.assertEqual(record['remaining'][-1],left)
            self.assertRaises(ValueError,g.checked,base,16482514,record['guard'],target)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
