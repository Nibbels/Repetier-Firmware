"""Cross-check the TX exclusion with a direct chronological count."""
import unittest
from joint.solo_restart_gate import required


class Gate(unittest.TestCase):
    def test_strictly_prior(self):
        # Put both first events as late as possible. Update only AFTER the
        # hypothetical TX at this clock to allow an unfavourable tie.
        paid = peak = 0
        for s in range(1,9771):
            peak = max(peak,s-paid)
            self.assertEqual(required(s+1280),peak+1)
            if s%640==0:
                paid+=66
            if s%4096==0:
                paid+=232

    def test_endpoints(self):
        self.assertEqual(required(1280),0)
        self.assertEqual(required(1281),2)
        # At both maxima the cheaper equality is insufficient. Ignoring
        # the previous COMPB endpoint would fail one tick before 9770.
        self.assertEqual(required(8192+1280),7169)
        self.assertEqual(required(9769),7169)
        self.assertEqual(required(9770),7169)
        self.assertEqual(required(9771),7170)

    def test_invalid(self):
        for v in (-1,True,9770.0):
            with self.assertRaises(ValueError):
                required(v)
