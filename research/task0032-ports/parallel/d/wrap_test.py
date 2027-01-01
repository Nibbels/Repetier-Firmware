"""Neither missing ADC results nor timer equality are optimistic successes."""
import unittest
from parallel.d import wrap


class WrapTests(unittest.TestCase):
    def setUp(self):
        self.bounds = wrap.limits(1402, 1321, 95)

    def test_strict_timer_deadlines(self):
        for bad in (dict(ocr=4032), dict(ack=16384)):
            with self.assertRaises(ValueError):
                wrap.limits(1402, 1321, 95, **bad)
        self.assertEqual(wrap.limits(1402,1321,95,ocr=4031,ack=16383)['compbSelection'], 3919)

    def test_conversion_equality(self):
        slack = 2*wrap.GRID-self.bounds['compbReti']
        wrap.limits(1402, 1321, 95, conversion=slack-1)
        with self.assertRaises(ValueError):
            wrap.limits(1402, 1321, 95, conversion=slack)

    def test_skip_rotation(self):
        # For each B after a successful publication branch on success and,
        # only when the previous B succeeded, on a missing result. Coalesce
        # only histories agreeing on the whole state used by the recurrence.
        states = {(0, True)}
        for b in range(1, 257):
            states = {(n+1, True) for n,_ in states} | {(n,False) for n,ok in states if ok}
            if b in (64, 192, 256):
                self.assertEqual(min(n for n,ok in states), b//2)
            if b == 255:
                self.assertIn((127,False), states)
        self.assertEqual(self.bounds['stampAge'], 256*4096 + self.bounds['compbReti'])

    def test_all_timer3_dividers(self):
        b = self.bounds
        for extra, expect in ((0, 6250), (1, 6251)):
            age = b['stampAge']+b['consumeMargin']+extra
            self.assertEqual(max((age+p)//256 for p in range(256)), expect)

    def test_frame_and_compare(self):
        # Last event just happened or is coincident: choose strictly later.
        frame = []
        for phase in range(0, 256, 2):
            x = phase
            for n in range(1, 129):
                if not x:
                    frame.append(n)
                    break
                x = (x+2) & 255
        self.assertEqual(sorted(frame), list(range(1,129)))
        self.assertEqual(self.bounds['timer5Low'], 256+max(frame)*4096+3834+1321)
        self.assertEqual(self.bounds['timer3Low'], 256+4096+3834+95)
        self.assertEqual(self.bounds['wdiFalling'], (62+63)*4096+5236)

    def test_odd_counter_invalid(self):
        self.assertNotIn(0, [(1+2*n) & 255 for n in range(256)])


if __name__ == '__main__':
    unittest.main()
