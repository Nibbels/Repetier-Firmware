from unittest import TestCase

from joint import wait_rxbraketimer as t


class BrakeTimer(TestCase):
    def test_calendar(self):
        self.assertEqual([t.cadence(k) for k in (912,913,986,1052,1401)],[1072,1072,1159,1263,14659])
        self.assertRaises(ValueError,t.cadence,1402)
        self.assertEqual(t.floor(2689012,705,913,1220),3027893)
        self.assertEqual(t.floor(3195133,986,1052,1220),3309563)
        self.assertEqual(t.floor(3195133,986,1402,1220),4328702)

    def test_pending_flag(self):
        self.assertEqual(t.floor(3000000,990,991,1220),2998780)
        self.assertRaises(ValueError,t.floor,3000000,990,990,1220)
        self.assertRaises(ValueError,t.floor,3000000,990,1403,1220)
        self.assertRaises(ValueError,t.floor,3000000,990,1402,1600)

    def test_wall(self):
        self.assertEqual(t.service.service(2393,9800,True),9702)
        self.assertRaises(ValueError,t.service.service,2491,9800,True)
        path = dict(anchor=[575,629],afterProbe=115,head=163,full=2393)
        self.assertEqual(t.timer.interval(path,t.cadence(1401),1220,9702),(15230,25586))

    def test_pins(self):
        for name,pin in t.PINS.items():
            self.assertRaises(ValueError,t.s.load,name,b'{}\n',pin)
