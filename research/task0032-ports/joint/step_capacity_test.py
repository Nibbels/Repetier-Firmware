"""E admission and the one-clock boundary for the marked return."""
import unittest

from joint import step_capacity as e


class Capacity(unittest.TestCase):
    def test_matrix(self):
        rows = e.bounds()
        self.assertEqual(rows['zero'],[[204,217,219],[226,239,241],[256,269,271]])
        self.assertEqual(rows['marked'],[[218,231,233],[240,253,255]])
        self.assertEqual(max(map(max,rows['marked'])),255)
        self.assertGreater(max(rows['zero'][2]),max(rows['zero'][1]))

    def test_signed_balance(self):
        for q in range(-32767,16385):
            low,high = q,q+16383
            self.assertTrue(-32768<=low<=high<32768)
            for forward in (False,True):
                # Signed AVR comparisons after subtracting the threshold.
                threshold = 0x3fff if forward else 0x8003
                less = (q^0x8000)&0xffff < threshold^0x8000
                rejected = (not less) if forward else less
                self.assertEqual(rejected,not -32767<=q+(2 if forward else -2)<=16384)
                if rejected:
                    self.assertTrue(low>=16383 if forward else high<=-16383)

    def test_next(self):
        top,available = e.next_compare()
        self.assertEqual((top,available),(670,649))
        self.assertGreater(top,available)
        self.assertLessEqual(top-66,available)
        # One A before RX, with the old marker and the long grant.
        read = 84+255+516+160+231+1+33
        self.assertEqual(read,1280)
        self.assertLess(read-2,1280)


if __name__=='__main__':
    unittest.main()
