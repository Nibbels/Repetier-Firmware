import unittest

from joint import wait_rxepoch as epoch


class Epoch(unittest.TestCase):
    def test_idle(self):
        flags = epoch.grid(7168)
        self.assertEqual(flags,[-12+3001*j for j in range(12)])
        self.assertEqual(flags[5:7],[14993,17994])
        self.assertLess(flags[5],epoch.LF)
        self.assertGreater(flags[6],epoch.LF)
        self.assertLess(2667+flags[-2],34834)
        self.assertGreater(2667+flags[-1],34834)
        self.assertEqual(epoch.grid(7168,2872),flags)
        self.assertRaises(ValueError,epoch.grid,7168,2873)

    def test_age(self):
        # A retry TOP exactly 3000 still leaves an entire idle period.
        self.assertEqual(epoch.grid(42014-3000),[-12,2989])
        self.assertEqual(epoch.grid(42014-2999),[-12])
        for age in range(0,42015,137):
            n = len(epoch.grid(age))-1
            self.assertTrue(all(age+3001*j+3000<=42014 for j in range(n)))
            self.assertGreater(age+n*3001+3000,42014)

    def test_only_emissions_accelerate(self):
        self.assertEqual([epoch.state(n) for n in range(13)],
                         [15,14,13,12,11,10,9,10,11,12,13,14,15])
        self.assertEqual(epoch.cadence.cadence()[epoch.state(3)],42014)
        # An unrecorded fourth pulse invalidates the 12-flag claim.
        self.assertLess(epoch.cadence.cadence()[epoch.state(4)],7168+11*3001)

    def test_bad_arguments(self):
        for count in (True,-1,13,2.0):
            self.assertRaises(ValueError,epoch.state,count)
        for args in ((True,),(-1,),(1<<24,),(0,True),(1,-1),(0,2872.0)):
            self.assertRaises(ValueError,epoch.grid,*args)
