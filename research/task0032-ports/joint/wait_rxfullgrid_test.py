from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxfullgrid as g


def inputs():
    cut = dict(at=13277923,through=16391353,
               timer3=dict(guard=16454938,nextWrap=24074778,remaining=[12415,253],target=35775),
               timer5=dict(guard=16469018,nextWrap=24082458,remaining=[12470,308],target=35800))
    t3 = dict(guard=18005018,nextWrap=24074778,remaining=[12439,6308],target=41830)
    t5 = dict(guard=18013210,nextWrap=24082458,remaining=[12471,6340],target=41832)
    return cut,dict(through=16391353,timer3=t3,timer5=t5)


class FullGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(392,99,98))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122593,7850])
        self.assertEqual(g.calendar(16388826,16388826),([(30889,16388826,280)],[]))
        self.assertEqual(g.calendar(17191642,17191642),([(31085,17191642,267)],[]))
        self.assertEqual(g.calendar(17990298,g.END),([],[(8449,17990298,80)]))
        self.assertRaises(AssertionError,g.core.seam,g.old,b,o[:-1],g.BEGIN,g.END)
        self.assertTrue(g.BEGIN<g.old.TIMES[-1]+15359<=g.old.END)

    def test_linked_indices(self):
        # The preceding module provides the graph and also determines the
        # shared edge. Changing its graph limit must not move this edge.
        def visit(root,archive):
            with patch.object(g.base,'LAST',g.old.LAST):
                return [(n,g.base.cuts(n)) for n,f,c in g.old.calendar()[0]]
        with patch.object(g.old,'linked',visit):
            cases = g.linked(None,None)
        self.assertEqual([n for n,_ in cases],list(range(30888,31280)))
        self.assertEqual(g.old.LAST,30888)
        self.assertEqual(g.base.LAST,27760)

    def test_guard(self):
        cut,guards = inputs()
        def extend(until):
            return g.extend(cut,guards,14821732,until,g.BEGIN,g.old.END)
        expanded = extend(g.END+g.t.B_MAX)
        self.assertEqual([expanded[k]['remaining'][-1] for k in ('timer3','timer5')],[52,84])
        self.assertEqual(extend(18005017)['timer3']['remaining'][-1],5)
        self.assertRaises(ValueError,extend,18005018)
        self.assertRaises(ValueError,extend,16391352)
        guards['timer5']['target'] -= 1
        self.assertRaises(ValueError,extend,g.END+g.t.B_MAX)

    def test_wrapped_target(self):
        # A future equality after wrap, while the checked interval ends before TOV3.
        record = g.checked(7297562,21277258,23149524,1571)
        self.assertEqual(record['remaining'],[12499,5186])
        self.assertEqual(record['guard'],24475930)
        self.assertRaises(ValueError,g.checked,7297562,21277258,24074778,1571)
        self.assertRaises(ValueError,g.checked,7297562,21277258,23149524,1573)
        self.assertRaises(ValueError,g.checked,7297562,21277258,23149524,67107)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual([k for k,r in enumerate(rows,176) if r[0]>339],[178,179,187])
        self.assertEqual([k for k,r in enumerate(rows,176) if r[-1]>350],[178,179,180])
        self.assertEqual(rows[2],[493,30976,573])
        self.assertEqual(rows[3],[498,31008,578])
        self.assertEqual(rows[-1],[407,31248,350])
        self.assertEqual([r for r in g.pairs() if r[-1]>578],[(31200,17662682,8429,584)])
        self.assertEqual(g.old.windows()[-1],[339,30888,356])
        self.assertEqual(g.base.LAST,27760)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
