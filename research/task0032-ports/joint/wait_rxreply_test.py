from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxreply as reply


class Reply(TestCase):
    def test_credit_length(self):
        for line in (15,99,100,268):
            ready = 82+1280
            end = ready+(7 if line<=99 else 8)*640
            self.assertEqual(reply.bound(line,1280),dict(ready=ready,wire=end,nextByte=end+1280))
        with patch.dict(reply.credit.ACK,{15:b'ok\r\n'}):
            self.assertRaises(AssertionError,reply.bound,15,1280)

    def test_scope(self):
        for line,price in ((14,1280),(269,1280),(15,0),(15,True),(True,1)):
            self.assertRaises(ValueError,reply.bound,line,price)
        prices = dict.fromkeys(range(15,269),1280)
        data = reply.report(prices)
        self.assertEqual(data['afterC'],dict(ready=25442,wire=29922,nextByte=31202))
        self.assertEqual(data['executions'],2032)
        del prices[198]
        self.assertRaises(ValueError,reply.report,prices)

    def test_shorter_case(self):
        prices = dict.fromkeys(range(15,269),1281)
        prices[99],prices[100] = 1280,1279
        data = reply.report(prices)
        self.assertEqual(data['lastByteCost'],1281)
        self.assertEqual(data['minimum'][15]['nextByte'],7122)
        self.assertEqual(data['minimum'][100]['nextByte'],7761)
