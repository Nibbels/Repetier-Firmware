"""Cross-check the ready-TX predecessor bounds by explicit service words."""
from itertools import permutations
import unittest

from joint import booking, carry


class History(unittest.TestCase):
    def test_orders(self):
        due = carry.bound()
        high = [0]*8
        for word in set(permutations('ABORRRR')):
            for n in range(8):
                prefix = word[:n]
                # Drop the future O when pricing a prefix with a lone B.
                charge = dict(A=233,B=739 if 'O' in prefix else 850,O=87,R=82)
                high[n] = max(high[n],carry.OWN[n]+sum(charge[x] for x in prefix))
        self.assertEqual(list(due),high)
        self.assertEqual(carry.check()['ifRxFirstNextBO'],84)

    def test_one_more(self):
        with self.assertRaises(AssertionError):
            carry.bound(rx_age=120)
        with self.assertRaises(AssertionError):
            carry.bound(pwm_age=1592)

    def test_previous_service(self):
        self.assertEqual(booking.previous(2321),(1367,1212))
        with self.assertRaises(AssertionError):
            booking.previous(2320)


if __name__=='__main__':
    unittest.main()
