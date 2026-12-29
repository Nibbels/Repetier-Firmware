from itertools import product
from unittest import TestCase

from joint import wait_hotonly as h


class ChannelZero(TestCase):
    def test_orders(self):
        for tx,old,grant in product((61,74,78,84),(570,587,593,563,580,586,605,611),(321,334,368,381)):
            if old>593 and grant>334:
                self.assertRaises(ValueError,h.envelope,tx,old,grant)
                continue
            row = h.envelope(tx,old,grant)
            first,third = [],[]
            for before in range(4):
                ready = tx+old+grant
                reads = []
                for i in range(3):
                    if i==before:
                        ready += 231+2
                    reads.append(ready+33)
                    ready += 82+2
                first.append(reads[0])
                third.append(reads[-1]-33)
            self.assertEqual(row['first'],max(first))
            self.assertEqual(row['third'],max(third))
            for x in range(1,tx+1):
                self.assertEqual(max(first)<x+1280,x>=row['strictFrom'])
                self.assertEqual(max(first)<x+1312,x>=row['modelFrom'])

    def test_two_clock_margin(self):
        v = h.envelope(84,593,368)
        self.assertEqual(1313-v['first'],2)
        self.assertEqual(v['strictFrom'],32)
        self.assertEqual(h.envelope(74,586,368)['strictFrom'],15)
        self.assertEqual(h.envelope(84,593,381)['modelFrom'],13)

    def test_inactive_hotend(self):
        self.assertLess(h.envelope(84,593,334)['first'],1281)
        self.assertEqual(h.envelope(74,611,321)['first'],1272)
        self.assertEqual(h.envelope(84,611,321)['strictFrom'],3)
        self.assertEqual(h.envelope(84,611,334)['modelFrom'],1)

    def test_unpriced(self):
        for args in ((85,593,368),(84,595,368),(74,586,392)):
            self.assertRaises(ValueError,h.envelope,*args)
