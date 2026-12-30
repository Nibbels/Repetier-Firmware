from unittest import TestCase

from joint import wait_rxturngrid as g


def inputs():
    cut = dict(timer3=dict(wrap=7297562),timer5=dict(wrap=7305242))
    t3 = dict(guard=11598106,nextWrap=24074778,remaining=[12413,6305],target=16803)
    t5 = dict(guard=11612954,nextWrap=24082458,remaining=[12471,6363],target=16831)
    return cut,dict(through=9985209,timer3=t3,timer5=t5)


class TurnGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(392,99,98))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122593,7850])
        self.assertEqual(g.calendar(9982682,9982682),([(29325,9982682,280)],[]))
        self.assertEqual(g.calendar(10785498,10785498),([(29521,10785498,267)],[]))
        self.assertEqual(g.calendar(11584154,g.END),([],[(8058,11584154,80)]))
        self.assertRaises(AssertionError,g.seam,g.old,b,o[:-1],g.BEGIN,g.END)
        self.assertRaises(AssertionError,g.seam,g.old,b[1:],o,g.BEGIN,g.END)

    def test_guard(self):
        cut,guards = inputs()
        until = g.END+g.t.B_MAX
        extended = g.extend(cut,guards,until)
        self.assertEqual([extended[k]['remaining'][-1] for k in ('timer3','timer5')],[49,107])
        self.assertEqual(g.extend(cut,guards,11598105)['timer3']['remaining'][-1],5)
        self.assertRaises(ValueError,g.extend,cut,guards,11598106)
        self.assertRaises(ValueError,g.extend,cut,guards,9985208)
        self.assertRaises(ValueError,g.extend,cut,guards|dict(through=g.old.END),until)
        guards['timer5']['remaining'][-1] -= 1
        self.assertRaises(ValueError,g.extend,cut,guards,until)
        self.assertRaises(ValueError,g.checked,7297562,g.fg.AT,until,16900)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual([k for k,r in enumerate(rows,107) if r[0]>339],[107,108,112,116,119,122])
        self.assertEqual([k for k,r in enumerate(rows,107) if r[-1]>350],[107,108,112,119,122])
        self.assertEqual(rows[5],[498,29472,578])
        first = g.TIMES[5]
        b,o = g.calendar(first-2109,first+14686)
        self.assertEqual((len(b),len(o)),(5,2))
        self.assertEqual((b[0][1]-first,o[0][1]-first),(-1720,-1784))
        self.assertEqual(rows[9],[410,29560,350])
        self.assertEqual(g.calendar(10953434,10953434),([(29562,10953434,410)],[]))
        self.assertEqual(rows[-1],[493,29696,573])
        self.assertEqual(g.old.windows()[-1],[558,29312,638])
        self.assertEqual(g.base.LAST,27760)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
