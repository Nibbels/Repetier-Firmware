from unittest import TestCase

from joint import wait_rxlastspan as p


class LastSpan(TestCase):
    def setUp(self):
        self.starts=[23146997,26346997,27546997,31146997]

    def test_arrivals(self):
        rows=p.boundary(23071175,self.starts)
        self.assertEqual([r[2] for r in rows],[23147637,26347637,27547637,31147637])
        self.assertEqual(self.starts[0]-(23071175+p.full.rx.p.TAIL),73903)

    def test_wrong_boundary(self):
        self.assertRaises(ValueError,p.boundary,23071174,self.starts)
        for starts in (self.starts[:1],self.starts[::-1],[self.starts[0]]*4):
            self.assertRaises(ValueError,p.boundary,23071175,starts)
        self.assertRaises(ValueError,p.replay,None,[dict(packet=n) for n in (235,236,238)],self.starts)

    def test_preceding_join(self):
        self.assertEqual(p.x.trajectory(237)['joins'],[6766])
        self.assertEqual(p.x.trajectory(237)['base'],[6767])
        self.assertEqual(p.PAIRS[237],(32520,8759,270))
