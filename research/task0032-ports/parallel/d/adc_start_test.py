"""Strict startup and consumption boundaries for the X44 regular ADC."""
import unittest
from parallel.d import adc_start as a


class Tests(unittest.TestCase):
    def test_strict_clock(self):
        d = a.timeline(19,9)
        self.assertEqual((d['throughClear'],d['firstB'],d['firstWindow']),
                         (2377,18761,286504))
        self.assertEqual(a.timeline(19+d['margin']-1,9)['margin'],1)
        with self.assertRaises(ValueError):
            a.timeline(19+d['margin'],9)
        with self.assertRaises(ValueError):
            a.timeline(19,9,conversion=8192-4032-1567)

    def test_static_compare(self):
        # Before the first service OCR0B does not move. A simultaneous
        # clear may leave the current event or require the next revolution.
        ages = []
        for tick in range(256):
            for phase in range(64):
                delta = (64-tick)%256
                ages.append((delta+1)*64-phase)
        self.assertEqual(sorted(ages),list(range(1,16385)))

    def test_steady(self):
        for i,row in a.steady().items():
            self.assertEqual(row['compbSelection'],3834)
            self.assertEqual(row['compbReti'],4966 if i==18 else 4826)
            self.assertEqual(row['stampAge'],1053542 if i==18 else 1053402)
            self.assertEqual(row['timer3Low'],8281)
            self.assertEqual(row['timer5Low'],529510 if i==18 else 529370)
            self.assertEqual(row['stampAge']+row['consumeMargin'],6250*256)
            age = row['stampAge']+row['consumeMargin']
            self.assertEqual(max((age+p)//256 for p in range(256)),6250)
            self.assertEqual(max((age+1+p)//256 for p in range(256)),6251)
