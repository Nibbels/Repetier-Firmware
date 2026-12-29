"""X44 #2995, positive grants in the existing recent profile only."""
import unittest

from joint import grant_clock as grant


class Grant(unittest.TestCase):
    def setUp(self):
        self.table = {grant.PRE:(1,521,523,525,527,529,531),
                      grant.CLI:tuple(range(520,533,2)),0xe434:(1,2,522,524,526,528,530)}

    def test_curves(self):
        for tx in (74,84):
            data = ('recent',tx,1,{},self.table,{},'rest')
            row = grant.restrict(data)
            self.assertEqual(row[4][grant.CLI],(516,518,520,522,524,526,528))
            self.assertEqual(row[4][grant.PRE],(1,517,519,521,523,525,527))
            self.assertEqual(row[4][0xe434],self.table[0xe434])
            self.assertEqual(data[4][grant.CLI][0],520)
            self.assertEqual(row,grant.restrict(row))
            self.assertEqual(row[-1],'rest')

    def test_only_recent(self):
        data = ('broad',84,1,{},self.table,{})
        self.assertIs(grant.restrict(data),data)
        with self.assertRaises(AssertionError):
            grant.restrict(('recent',84,1,{},self.table,{grant.PRE:()}))
        with self.assertRaises(AssertionError):
            grant.restrict(('unknown',84,1,{},self.table,{}))

    def test_smaller_and_incomplete(self):
        data = ('recent',84,1,{},{grant.CLI:(392,394,396,398,400,402,404)},{})
        self.assertEqual(grant.restrict(data),data)
        with self.assertRaises(ValueError):
            grant.restrict(('recent',84,1,{},{grant.CLI:(520,)},{}))


if __name__=='__main__':
    unittest.main()
