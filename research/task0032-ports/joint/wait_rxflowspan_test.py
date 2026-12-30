from unittest import TestCase

from joint import wait_rxflowspan as p


class FlowSpan(TestCase):
    def test_charges(self):
        for n,(b,o,cost) in p.PAIRS.items():
            shape=p.x.trajectory(n)
            booking,=shape['base']
            self.assertTrue(all(k<booking for k in shape['joins']))
            a=p.fg.cut.CUTS[n-219]
            t=p.fg.cut.FIRST[n-219]
            bs,os=p.fg.cut.grid.calendar(a,t+15359)
            f,=(at for k,at,c in bs if (k,c)==(b,cost))
            self.assertIn((o,f-64,80),os)
            self.assertEqual(len(os),1+int(n in (225,234)))

    def test_overlap(self):
        t=p.fg.cut.FIRST[222-219]
        self.assertEqual(p.x.trajectory(222)['base'],[6341])
        bs,os=p.fg.cut.grid.calendar(p.fg.cut.CUTS[222-219],t+15359)
        self.assertEqual(bs[-1][0],32160)
        self.assertEqual(bs[-1][-1]+os[-1][-1],578)
        self.assertEqual(84+33+231+349+578,1275)

    def test_no_booking(self):
        for n in (223,233):
            self.assertEqual(p.x.trajectory(n)['base'],[])
