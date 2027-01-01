"""UART shift and end-of-window boundaries for the two six-frame restarts."""
from unittest import TestCase
from joint.solo_restart_six import FRAME, TX, phase_band, shift


class Shifter(TestCase):
    def test_strict_writes(self):
        self.assertEqual(shift([18152,18232,18952]),(18152,480,408))
        self.assertEqual(shift([1,640,642]),(1,1,639))
        for writes in ([0], [1,1], [1,641], [1,642], [1,100,640], [False,42]):
            self.assertRaises(ValueError,shift,writes)

    def test_phase(self):
        # Endpoints are tested against the actual 98-byte grid. A simultaneous
        # byte end is deliberately not included in the exclusion.
        wire = range(FRAME,99*FRAME,FRAME)
        low,high = phase_band(408)
        self.assertEqual((low,high),(-231,323))
        for delta in (low-1,low,0,high,high+1):
            ready = 18152+delta+5*FRAME
            first = next(t for t in wire if t>=ready)
            self.assertEqual(first-ready,shift([ready,ready+42])[2])
            self.assertEqual(first-ready>TX,low<=delta<=high)

    def test_older_ready(self):
        # If another interrupt covers the preceding NOP, the same grid
        # can put an RX inside TX. The free boundary is essential.
        ready = 18152+5*FRAME
        end = ready+408
        self.assertEqual(end%FRAME,0)
        self.assertEqual(end-(ready+407),1)
        for x in (end-(ready+407),0,TX,FRAME):
            self.assertRaises(ValueError,phase_band,x)
