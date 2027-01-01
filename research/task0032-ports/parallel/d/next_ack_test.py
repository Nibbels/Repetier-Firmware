import unittest

from parallel.d import next_ack as a


class TestCredit(unittest.TestCase):
    def test_credit_order(self):
        for last in range(19,273):
            need = last-4
            self.assertEqual(a.gate(last, need-1), 'later')
            self.assertEqual(a.gate(last, need-1, need), 'current')
            self.assertEqual(a.gate(last, need), 'earlier')
            self.assertEqual(a.gate(last, need, need+1), 'earlier')
        for args in ((18,14), (63,57), (63,63), (63,58,60), (63,62,63)):
            with self.assertRaises(ValueError):
                a.gate(*args)

    def test_switch_and_lf(self):
        self.assertEqual(a.first_end(42), 1962)
        for busy in range(641):
            # One shift register, one UDR slot, empty slot at TX selection.
            start = next(t for t in range(641) if t >= 42 and t >= busy)
            self.assertEqual(a.first_end(42,busy), start+640+640+640)
        with self.assertRaises(ValueError):
            a.first_end(42,0,-1)

    def test_third_end(self):
        for bound,expected in [(4084,[1483,2123]),(3876,[1275,1915]),(3846,[1245,1885])]:
            for old,delay in enumerate(expected,1):
                cutoff = a.need_first(old,bound)
                self.assertEqual(a.first_end(42,extra=delay),cutoff)
                for first in (cutoff-1, cutoff):
                    count = sum(t <= bound for t in (first,first+640))
                    self.assertEqual(old+count, 2+(first < cutoff))

    def test_own_age(self):
        for old in (1,2):
            for pauses in ([0] if old == 1 else [0,1,290,291,640]):
                cap = a.age_limit(old,1962,84,49,pauses)
                self.assertEqual(cap,(1828 if old == 1 else 1188)-pauses)
                for x in range(1,85):
                    last = x + (old-1)*640 + pauses
                    self.assertLess(last+cap+49, 1962)
                    self.assertEqual(last+cap+1+49 == 1962, x == 84)

    def test_fixed_window_is_stronger_than_first_gap(self):
        # If LF was deferred, the third end may still precede the fixed bound.
        old = [1,641]
        serviced = [(900,982),(984,1066)]
        self.assertLess(old[-1], serviced[0][0])
        later_tx = 1068
        self.assertGreater(later_tx, serviced[-1][1])
        self.assertLess(a.first_end(later_tx+42),4084)
