from unittest import TestCase

from joint import wait_rxfeed as feed


class Quiet(TestCase):
    def setUp(self):
        self.open = {feed.front.WAIT,0x22b16,0x9d1c,0xafa6}
        self.stop = {feed.front.HEAT}
        self.rows = {p:(t,)*7 for p,t in (
            (feed.front.HEAT,368),(feed.FEED,284),(feed.pressure.CLI,274),
            (feed.MOTOR,214),(feed.front.WAIT,208),(0x22b16,199),
            (0x9d1c,316),(0x9d1e,316),(0xafa6,10))}
        self.arcs = {0x9d1c:{(1,0x9d1e)}}

    def check(self,prices=None):
        return feed.refine(feed.front.combine,self.rows,self.arcs,self.stop,prices or {},self.open)

    def test_feature_and_queue(self):
        kept,quiet = self.check({0x9d1e:(162,)*7})
        self.assertEqual((kept[0][0],quiet[0][0]),(274,208))
        self.assertEqual(self.check({feed.front.WAIT:(19,)*7})[1][0][0],199)
        self.open.add(feed.MOTOR)
        self.assertEqual(self.check()[1][0][0],214)
        self.open.add(feed.pressure.CLI)
        self.assertEqual(self.check()[1][0][0],274)

    def test_numeric_continuation(self):
        self.open.add(0x9d1e)
        self.assertEqual(self.check()[1][2][0],316)
        self.open.remove(0x9d1e)
        self.assertEqual(self.check()[1][2][0],208)

    def test_missing_tick_premise(self):
        self.stop.clear()
        self.assertRaises(AssertionError,self.check)
        self.stop.update({feed.front.HEAT,feed.FEED})
        self.assertRaises(AssertionError,self.check)
