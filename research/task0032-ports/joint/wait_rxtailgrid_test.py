from unittest import TestCase

from joint import wait_rxtailgrid as g


def inputs():
    cut = dict(at=10037538,through=13188281,
               timer3=dict(guard=13216026,nextWrap=24074778,remaining=[12420,113],target=23123),
               timer5=dict(guard=13225754,nextWrap=24082458,remaining=[12458,151],target=23131))
    t3 = dict(guard=14858010,nextWrap=24074778,remaining=[12434,6527],target=29537)
    t5 = dict(guard=14867994,nextWrap=24082458,remaining=[12473,6566],target=29546)
    return cut,dict(through=13188281,timer3=t3,timer5=t5)


class TailGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(394,99,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122749,7855])
        self.assertEqual(g.calendar(13185754,13185754),([(30107,13185754,349)],[]))
        self.assertEqual(g.calendar(13988570,13988570),([(30303,13988570,342)],[]))
        self.assertRaises(AssertionError,g.core.seam,g.old,b[1:],o,g.BEGIN,g.END)

    def test_guard(self):
        cut,guards = inputs()
        at,until = 11676019,g.END+g.t.B_MAX
        extended = g.extend(cut,guards,at,until)
        self.assertEqual([extended[k]['remaining'][-1] for k in ('timer3','timer5')],[271,310])
        self.assertEqual(g.extend(cut,guards,at,14858009)['timer3']['remaining'][-1],5)
        self.assertRaises(ValueError,g.extend,cut,guards,at,14858010)
        self.assertRaises(ValueError,g.extend,cut,guards,at+256,until)
        self.assertRaises(ValueError,g.extend,cut,guards,at,13188280)
        self.assertRaises(ValueError,g.extend,cut,guards|dict(through=g.old.END),at,until)
        guards['timer5']['target'] -= 1
        self.assertRaises(ValueError,g.extend,cut,guards,at,until)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual([k for k,r in enumerate(rows,139) if r[0]>339],[139,142,145,150,155])
        self.assertEqual(rows[0],[349,30108,356])
        self.assertEqual(rows[11],[496,30336,576])
        first = g.TIMES[16]
        b,o = g.calendar(first-2109,first+14686)
        self.assertEqual((len(b),len(o)),(5,2))
        self.assertEqual([(n,f-first) for n,f,c in o],[(8236,-1917),(8237,14467)])
        self.assertEqual(rows[16],[498,30432,578])
        self.assertEqual(g.old.windows()[13],[498,30048,578])
        self.assertEqual(g.base.LAST,27760)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
