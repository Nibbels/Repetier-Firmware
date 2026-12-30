from unittest import TestCase

from joint import wait_rxshiftgrid as g


def inputs():
    cut = dict(at=8421651,through=11586745,
               timer3=dict(guard=11598106,nextWrap=24074778,remaining=[12413,49],target=16803),
               timer5=dict(guard=11612954,nextWrap=24082458,remaining=[12471,107],target=16831))
    t3 = dict(guard=13216026,nextWrap=24074778,remaining=[12420,6369],target=23123)
    t5 = dict(guard=13225754,nextWrap=24082458,remaining=[12458,6407],target=23131)
    return cut,dict(through=11586745,timer3=t3,timer5=t5)


class ShiftGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(395,99,99))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [122524,7770])
        self.assertEqual(g.calendar(11584154,11584218),([(29716,11584218,280)],[(8058,11584154,80)]))
        self.assertEqual(g.calendar(12387034,12387034),([(29912,12387034,267)],[]))
        self.assertRaises(AssertionError,g.old.seam,g.old,b,o[:1]+o[2:],g.BEGIN,g.END)
        self.assertRaises(AssertionError,g.old.join,b,o[:1]+o[2:])

    def test_guard(self):
        cut,guards = inputs()
        at,until = 10037538,g.END+g.t.B_MAX
        extended = g.extend(cut,guards,at,until)
        self.assertEqual([extended[k]['remaining'][-1] for k in ('timer3','timer5')],[113,151])
        self.assertEqual(g.extend(cut,guards,at,13216025)['timer3']['remaining'][-1],5)
        self.assertRaises(ValueError,g.extend,cut,guards,at,13216026)
        self.assertRaises(ValueError,g.extend,cut,guards,at+256,until)
        self.assertRaises(ValueError,g.extend,cut,guards,at,11586744)
        self.assertRaises(ValueError,g.extend,cut,guards|dict(through=g.old.END),at,until)
        guards['timer5']['target'] -= 1
        self.assertRaises(ValueError,g.extend,cut,guards,at,until)

    def test_packets(self):
        rows = g.windows()
        self.assertEqual([k for k,r in enumerate(rows,123) if r[0]>339],[123,134,136])
        self.assertEqual([k for k,r in enumerate(rows,123) if r[-1]>350],[123,127,134,136])
        self.assertEqual(rows[0],[345,29716,360])
        self.assertEqual(rows[4],[339,29812,415])
        first = g.TIMES[7]
        b,o = g.calendar(first-2109,first+14686)
        self.assertEqual((len(b),len(o)),(5,2))
        self.assertEqual([(n,f-first) for n,f,c in o],[(8098,-1827),(8099,14557)])
        self.assertEqual(rows[11],[495,29984,580])
        self.assertEqual(g.calendar(12681882,12681946),([(29984,12681946,495)],[(8125,12681882,85)]))
        self.assertEqual(rows[13],[498,30048,578])
        self.assertEqual(g.old.windows()[-1],[493,29696,573])
        self.assertEqual(g.base.LAST,27760)

    def test_inputs(self):
        for start,end in ((g.BEGIN-1,g.END),(g.END,g.END+1),(g.END,g.BEGIN),(g.BEGIN,float(g.END))):
            self.assertRaises(ValueError,g.calendar,start,end)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
