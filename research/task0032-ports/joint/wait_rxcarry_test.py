import unittest
from joint import wait_rxcarry as r


class Timing(unittest.TestCase):
    def test_release_ties(self):
        self.assertTrue(r.can_use_all([(507,80)],74))
        self.assertFalse(r.can_use_all([(508,80)],74))
        self.assertTrue(r.can_use_all([(588,286),(209,80)],74))
        self.assertFalse(r.can_use_all([(589,286),(209,80)],74))

    def test_first_read_must_wait(self):
        self.assertEqual(r.flags(4,2,True),[(849,80),(913,286)])
        self.assertFalse(r.can_use_all([(607,82),*r.flags(4,2,True)],74))
        self.assertTrue(r.can_use_all([(607,82),*r.flags(5,2,True)],74))

    def test_earlier_service(self):
        self.assertEqual(r.flags(6,2,True),[(-431,80),(-367,286)])
        self.assertEqual(r.case(6,2),(1058,1279))
        # A previously completed timer cannot force a smaller elapsed
        # time budget for the no-carry alternative.
        self.assertEqual(r.case(19,1),(1278,1279))
        self.assertEqual(r.case(6,1),(1289,1279))

    def test_effect_of_timer1(self):
        self.assertEqual(r.profile()[1]['open'],[7,33,57,58,59])
        self.assertEqual(r.profile(fresh=False)[1]['open'],[58,59])
        self.assertEqual(r.profile(resume=False)[1]['open'],[57,58,59])
        self.assertEqual(r.profile(fresh=False,resume=False)[1]['open'],[])

    def test_scope_and_strict_boundary(self):
        self.assertRaises(ValueError,r.case,0,3)
        self.assertRaises(ValueError,r.case,63,2)
        self.assertRaises(ValueError,r.case,12,1,tx=73)
        no_heat = r.b.front.CURVES['noHeater']
        self.assertEqual(r.case(55,2,no_heat,resume=False),(1279,1279))
        self.assertGreater(r.case(55,2,no_heat,tx=84,resume=False)[0],1279)
