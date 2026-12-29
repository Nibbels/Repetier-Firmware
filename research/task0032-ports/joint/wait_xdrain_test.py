from itertools import product
from unittest import TestCase

from joint import wait_xdrain as d


class XDrain(TestCase):
    def test_deadlines(self):
        for short in (False,True):
            b,gap = (467,230) if short else (850,2470)
            row = d.gate(22,b,gap)
            self.assertTrue(row['excluded'])
            # Even allow every predecessor to start immediately, both
            # orders of B, and all 22 own clocks before every prefix.
            prices = []
            for a,k,o,r in product(range(3),range(3),range(3),range(8)):
                for costs in ((850,b),(b,850)):
                    prices.append(22+262*a+sum(costs[:k])+87*o+82*r)
            self.assertEqual(max(prices),row['last'])
            self.assertEqual(row['margin'],89 if short else 174)
            self.assertTrue(d.gate(21+row['margin'],b,gap)['excluded'])
            self.assertFalse(d.gate(22+row['margin'],b,gap)['excluded'])
        self.assertFalse(d.gate(22,850,230)['excluded'])

    def test_rx(self):
        # Three pending bytes occupy the shift register, two let the
        # next character complete immediately. No RX in flight at SBI.
        self.assertEqual([d.w.received(3167,i) for i in range(4)],[5,6,7,7])
        self.assertEqual([d.w.received(3168,i) for i in range(4)],[5,6,7,8])

    def test_separation(self):
        dist = d.separation(666,22)
        self.assertEqual((dist['priorBusy'],dist['fromSelection'],dist['fromWrite']),
                         (644,718,676))
        for gap in (662,663,666):
            # Charge a nested TX even at the last possible selection.
            for age,duration in product(range(23),(74,78,84)):
                self.assertGreaterEqual(gap-age+duration-42,gap-22+32)
            self.assertEqual(d.separation(gap,22)['separated'],gap>662)

    def test_nonempty_survivors(self):
        # Remain enabled throughout. Either the old UDR accounts for
        # this ledger or at least one writing TX is mandatory. A new
        # busy UDR at the next ledger needs another write in between.
        for n,busy in product(range(64),(False,True)):
            states = {(n,busy)}
            k = 0
            while states:
                after = {(count-1,False) for count,full in states if count}
                after.update((count,False) for count,full in states if full)
                states = after|{(count-1,True) for count,_ in after if count}
                k += 1
            self.assertEqual(k,d.windows(n,initial=busy))

    def test_head(self):
        self.assertEqual(d.bound(18,1,13),20)
        self.assertEqual(d.bound(18,11,7),20)
        self.assertEqual(d.bound(18,12,7),21)
        self.assertEqual(d.bound(18,18,7),27)
        self.assertEqual(d.windows(1,13),16)
        self.assertEqual(d.windows(18,initial=False),19)
        self.assertEqual(d.windows(19),21)
        self.assertEqual(d.windows(0,initial=False),1)

    def test_bad_arguments(self):
        for bad in (True,-1,64,1.5):
            self.assertRaises(ValueError,d.windows,bad)
        self.assertRaises(ValueError,d.bound,18,19,7)
        self.assertRaises(ValueError,d.windows,3,-1)
        self.assertRaises(ValueError,d.windows,3,0,1)
        self.assertRaises(ValueError,d.separation,10,20)
        self.assertRaises(ValueError,d.gate,22,851)
        self.assertRaises(ValueError,d.gate,-1)
