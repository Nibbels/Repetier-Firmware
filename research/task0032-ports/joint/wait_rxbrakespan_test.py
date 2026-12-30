from unittest import TestCase

from joint import wait_rxbrakespan as t


class BrakeSpan(TestCase):
    clock = dict(service=dict(compa=1599,compb=1917,overflow=2109))
    prices = [555,557,558,734,791]

    def test_feature(self):
        r = t.band(dict(off=True,at=2689012),2540784,2717326,3027893,self.clock,self.prices)
        self.assertEqual(r['pair'],(27552,2720474,7517,578))
        self.assertEqual(r['byRun'],[1253,1511,1650])

    def test_single_more_expensive(self):
        r = t.band(dict(off=True,at=3195133),2941651,3264773,3309563,self.clock,self.prices)
        self.assertEqual((r['one'],r['pair'][-1]),(404,350))
        self.assertEqual(r['byRun'],[1079,1337,1476])

    def test_fail_closed(self):
        for off,at in [(False,2689012),(True,2717326),(True,2540784+1919)]:
            self.assertRaises(ValueError,t.band,dict(off=off,at=at),2540784,2717326,
                              3027893,self.clock,self.prices)
