"""Arithmetic checks for the masked first W1C, independent of the AVR replay."""
from unittest import TestCase

from parallel.d import flag_pair as pair


class FlagPair(TestCase):
    def test_clock(self):
        self.assertEqual(pair.witness(), (20,20,21))
        for t in (117625599,117625601):
            with self.assertRaises(AssertionError):
                pair.witness(t,t-36308)

    def test_natural_edge(self):
        for old in range(256):
            counter = (old+1)%256
            self.assertEqual((old-counter)%256,255)
            for offset in range(2,256):
                new = (counter+offset)%256
                self.assertNotEqual(new,counter)
                self.assertEqual(new==old,offset==255)

    def test_windows(self):
        self.assertEqual(pair.deadlines(0),(22,24,27,192))
        self.assertEqual(pair.deadlines(1),(42,44,47,192))
        self.assertEqual(pair.deadlines(254),(42,44,47,16384))
        self.assertEqual(pair.deadlines(255),(45,47,50,16384))
        self.assertEqual(pair.deadlines(2**32-1),pair.deadlines(255))
        for wait in range(256):
            ocr,clear,enable,flag = pair.deadlines(wait)
            self.assertTrue(1 < ocr < clear < enable < 64 < flag)
            self.assertEqual(flag//64, min(256,max(3,wait+2)))
        for wait in (-1,2**32):
            with self.assertRaises(AssertionError):
                pair.deadlines(wait)
