from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxstart as r


class Grant(TestCase):
    def test_deadlines(self):
        b = r.budget()
        self.assertEqual(b['udr'],[1210,1047,1047,577])
        self.assertEqual(b['pre'],[1998,2545,3829,4999,6908,8000])
        self.assertEqual(b['adc'],[2020,3037,2865])
        self.assertEqual((b['lastTimer'],b['lastRX']),(1846,2546))
        self.assertEqual(min(b['adc'])-14*128,228)
        self.assertEqual(2*r.FRAME-max(b['udr']),70)

    def test_reject_broader_budgets(self):
        self.assertEqual(r.budget(pwm=842)['udr'][0]+r.RX-r.READ,1279)
        self.assertRaises(AssertionError,r.budget,pwm=843)
        self.assertRaises(AssertionError,r.budget,pwm=962)
        self.assertRaises(AssertionError,r.budget,fg=557+6)
        self.assertRaises(AssertionError,r.budget,timer=(126,(172,173,174),1572))

    def test_reject_phase_and_slot_changes(self):
        self.assertRaises(AssertionError,r.budget,timer=(57,(172,173,174),596))
        self.assertRaises(AssertionError,r.budget,timer=(126,(172,174,175),596))
        with patch.object(r,'T',tuple(t-70 for t in r.T)):
            self.assertRaises(AssertionError,r.budget)
        with patch.object(r,'B',tuple(t-10 for t in r.B)):
            self.assertRaises(AssertionError,r.budget)

    def test_trigger(self):
        r.host.methods()
        h = r.host.host()
        self.assertEqual(r.host.ascii_batch(h,13),13+11920)
        self.assertEqual(h.sender,[(10013,'G28\n')])
