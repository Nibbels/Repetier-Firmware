import unittest
from joint import wait_rxarm as arm


class FirstWarmup(unittest.TestCase):
    def test_deadline(self):
        for level in range(12,16):
            for age in (0,1,25173,25174):
                self.assertEqual(arm.floor(17994,3000,0,age,level),19995)
        self.assertEqual(19995-31*640,155)
        self.assertEqual(19995-(29*640+1279-33),189)

    def test_preconditions(self):
        for args in ((17993,3000,0,25174,12),(17994,2999,0,25174,12),
                     (17994,3000,1,25174,12),(17994,3000,0,25175,12),
                     (17994,3000,0,25174,11),(17994,3000,0,True,12)):
            self.assertRaises(ValueError,arm.floor,*args)

    def test_tie(self):
        self.assertRaises(ValueError,arm.backlog,19840)
        self.assertEqual(arm.backlog(19841),[1157,1116])
        self.assertEqual(arm.backlog(19995),[1157,1116])

    def test_without_intersection(self):
        old = arm.t.carry.profile()
        self.assertIn(30,old[0]['open'])
        self.assertIn(33,old[1]['open'])
        self.assertEqual(arm.t.carry.flags(29,1,True),[(1233,80)])
        self.assertEqual(arm.t.carry.flags(31,2,True),[(-47,80),(17,286)])
