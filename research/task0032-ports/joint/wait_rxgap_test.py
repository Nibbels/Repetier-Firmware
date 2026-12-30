from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxgap as g


class Variable(TestCase):
    def setUp(self):
        self.prices = [799,800,803,1070,1072]
        with patch.object(g.v,'END',g.END):
            self.rows = g.v.flags()

    def test_calendar(self):
        result = g.envelope(self.prices,self.rows)
        self.assertEqual(result['latency'],[1276,1625,1709])
        self.assertEqual((result['compb'],result['overflow'],result['span']),(1236,1248,3134))
        for index in (0,1,-1):
            self.assertRaises(AssertionError,g.envelope,self.prices,self.rows[:index]+self.rows[index:][1:])
        self.assertRaises(ValueError,g.envelope,self.prices[:4],self.rows)

    def test_boundaries(self):
        self.prices[2] += 3
        self.assertEqual(g.envelope(self.prices,self.rows)['latency'][0],1279)
        self.prices[2] += 1
        self.assertRaises(AssertionError,g.envelope,self.prices,self.rows)
        self.rows[1] = (730,322,355)
        self.assertRaises(AssertionError,g.timer,self.prices,self.rows)

    def test_shift(self):
        self.assertEqual(g.host()['lastEligible'],97754)
        self.assertEqual(g.credits(39598,88685),[94480,22,108560,5])
        self.assertEqual(g.credits(83034,93914),[97754,22,111834,0])
        self.assertEqual(g.credits(83035,94000)[1],21)
        self.assertEqual(g.credits(79760,93915)[-1],4)
        self.assertEqual(g.credits(99999,100000)[1::2],[0,0])
        for a,b in ((-1,300),(200,100),(True,5)):
            self.assertRaises(ValueError,g.credits,a,b)

    def test_one_by_one(self):
        for gap in range(0,20001):
            ack = 79760+gap
            expected = sum(80400+gap+i*640<=97754 for i in range(1,23))
            self.assertEqual(g.credits(ack,ack+4480)[1],expected)
