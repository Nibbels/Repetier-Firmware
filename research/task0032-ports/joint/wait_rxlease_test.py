import unittest

from joint import wait_rxlease as lease


class Compare(unittest.TestCase):
    def setUp(self):
        self.start = 19
        self.guard = (lease.TOP-4)*256
        self.row = [256,lease.AFTER,12501,1]

    def test_strict_guard(self):
        r = lease.periods(self.start,self.guard+255,[],[self.row])
        self.assertEqual((r['minGuard'],r['minFlag']),(1,1281))
        self.assertRaises(AssertionError,lease.periods,self.start,self.guard+256,[],[self.row])

    def test_final_tail(self):
        self.assertRaises(AssertionError,lease.periods,self.start,4_000_000,[],[self.row])
        self.assertRaises(AssertionError,lease.periods,self.start,257,[12],[self.row])
        self.assertRaises(AssertionError,lease.periods,self.start,256,[],[self.row])

    def test_retained_high_byte(self):
        for i,v in ((1,0xefce),(2,12502),(2,12499),(3,2)):
            row = self.row.copy()
            row[i] = v
            self.assertRaises(AssertionError,lease.periods,self.start,280,[],[row])
        self.row[2] -= 1
        self.assertEqual(lease.periods(self.start,280,[],[self.row])['count'],1)

    def test_wrap(self):
        rows = [[256*i+13,lease.AFTER,(i+12500)%65536,i%65536]
                for i in range(11000,88000,11000)]
        r = lease.periods(self.start,256*80000,[],rows)
        self.assertEqual(r['count'],7)
        self.assertEqual(r['minFlag'],1501*256-13)
