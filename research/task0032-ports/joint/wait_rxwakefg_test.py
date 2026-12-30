from unittest import TestCase

from joint import wait_rxwakefg as wake


class Wake(TestCase):
    def setUp(self):
        self.cli,self.motor = wake.pressure.CLI,wake.feed.MOTOR
        self.stop = {wake.front.HEAT}
        self.rows = {self.cli:(300,301,303,304,306,308,310),
                     self.motor:(214,269,274,279,281,295,300),
                     wake.feed.FEED:(284,)*7,0x9d1e:(316,)*7,0x277e4:(294,)*7,
                     wake.front.HEAT:(392,)*7,0x32fe0:(1,)+ (301,)*6}
        self.prices = {self.cli:(274,275,277,278,280,282,284)}
        self.profile = {self.cli,0x32fe0}

    def evaluate(self,discount=wake.QUEUED):
        result = wake.refine(wake.front.combine,self.rows,{0x32fe0:{(1,self.cli)}},
                             self.stop,self.prices,self.profile,discount)
        return tuple(t for t,_ in result)

    def test_feature_tick_with_queue(self):
        self.assertEqual(self.evaluate(),wake.QUEUED)
        self.assertEqual(self.evaluate(self.prices[self.cli])[2],277)
        self.assertEqual(self.prices[self.cli][0],274)

    def test_queue_unrestricted(self):
        self.profile.add(self.motor)
        self.assertEqual(self.evaluate(),wake.CURVE)
        self.assertEqual(self.evaluate()[2],274)

    def test_visible_remainder(self):
        for p in (wake.feed.FEED,0x9d1e,0x277e4):
            self.profile.add(p)
            self.assertRaises(AssertionError,self.evaluate)
            self.profile.remove(p)
        self.stop.clear()
        self.assertRaises(AssertionError,self.evaluate)

    def test_keep_both_pressure_decisions(self):
        self.profile.remove(self.cli)
        self.assertRaises(AssertionError,self.evaluate)
