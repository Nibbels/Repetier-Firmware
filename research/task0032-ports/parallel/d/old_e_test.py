"""Timing and cut controls for both possible last bookings."""
from unittest import TestCase
from parallel.d import old_e


class Cut(TestCase):
    def test_deadlines(self):
        for i in range(36,41):
            t = old_e.credit(i)
            self.assertEqual(t['fromBooking'],19585)
            self.assertEqual(t['oneOff'],4393+4234+64*(i+2))
            self.assertEqual(t['twoOff'],11315+2*(4234+64*(i+2)))
            self.assertEqual(t['twoSecond'],6922+t['oneOff'])
        self.assertRaises(ValueError,old_e.credit,35)
        self.assertRaises(ValueError,old_e.credit,41)

    def test_aperture(self):
        for a,want in [(0,1104),(145,1251),(231,1337)]:
            v = old_e.grant(a)
            self.assertEqual(v['charged'],want)
            self.assertEqual(v['strictFrom'],max(1,want-1279))
        # One clock later, simultaneous A and RX can go to A.
        v = old_e.grant(231)
        for key,d in [('afterDIR',2744),('afterPulse',2544)]:
            self.assertEqual(d-v[key]-1,1071)
        self.assertEqual(v['modelFrom'],26)
        self.assertEqual((v['tc'],v['zTc']),(1523,4525))
        self.assertEqual(v['third'],1554)
