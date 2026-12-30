from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxnexttailgrid as g


def inputs():
    cut = dict(at=11676019,through=14789817,
               timer3=dict(guard=14858010,nextWrap=24074778,remaining=[12434,271],target=29537),
               timer5=dict(guard=14867994,nextWrap=24082458,remaining=[12473,310],target=29546))
    t3 = dict(guard=16454938,nextWrap=24074778,remaining=[12415,6509],target=35775)
    t5 = dict(guard=16469018,nextWrap=24082458,remaining=[12470,6564],target=35800)
    return cut,dict(through=14789817,timer3=t3,timer5=t5)


class NextTailGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(393,99,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122667,7850])
        self.assertEqual(g.calendar(14787290,14787290),([(30498,14787290,355)],[]))
        self.assertEqual(g.calendar(15590106,15590106),([(30694,15590106,336)],[]))
        self.assertRaises(AssertionError,g.core.seam,g.old,b[1:],o,g.BEGIN,g.END)

    def test_pwm(self):
        self.assertEqual(g.calendar(16224986,16224986),([(30849,16224986,385)],[]))
        rows = []
        def check(skip):
            rows.append(skip-g.base.cuts(30849))
            return 385 if {0xdf6a,0xdf7c}<=skip else 379
        with patch.object(g.base,'LAST',g.LAST):
            self.assertEqual(g.pwm(30849,387,check),385)
            self.assertEqual(set(rows),{frozenset((x,y)) for x in (0xdf4e,0xdf6a)
                                         for y in (0xdf5c,0xdf7c)})
            self.assertRaises(ValueError,g.pwm,30849,381,check)
            self.assertRaises(ValueError,g.pwm,30848,381,check)
            self.assertRaises(ValueError,g.pwm,30721,387,check)

    def test_guard(self):
        cut,guards = inputs()
        def extend(until):
            return g.old.extend(cut,guards,13277923,until,begin=g.BEGIN,previous=g.old.END)
        expanded = extend(g.END+g.t.B_MAX)
        self.assertEqual([expanded[k]['remaining'][-1] for k in ('timer3','timer5')],[253,308])
        self.assertEqual(extend(16454937)['timer3']['remaining'][-1],5)
        self.assertRaises(ValueError,extend,16454938)
        self.assertRaises(ValueError,extend,14789816)
        guards['timer5']['target'] -= 1
        self.assertRaises(ValueError,extend,g.END+g.t.B_MAX)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual([k for k,r in enumerate(rows,159) if r[0]>339],[164,166])
        self.assertEqual([k for k,r in enumerate(rows,159) if r[-1]>350],[162,166,175])
        self.assertEqual(rows[7],[495,30656,575])
        self.assertEqual(rows[-1],[339,30888,356])
        self.assertEqual(g.END+1-g.TIMES[-1]-15359,778)
        self.assertEqual(g.old.windows()[16],[498,30432,578])
        self.assertEqual(g.base.LAST,27760)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
