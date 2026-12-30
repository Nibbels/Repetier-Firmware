"""X44 #2995, independent boundary controls for healthy replay."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activereplay as d


class ActiveReplay(TestCase):
    def test_ack_capacity(self):
        # The eighth byte matters. With seven retirements from full
        # and no other output, an eight-byte reply still cannot fit.
        for n in range(15,274):
            length = len(d.gap.reply(n))
            space = d.room.window(n)
            self.assertLessEqual(space+23,63)
            self.assertEqual(length,7 if n<100 else 8)
        self.assertEqual(d.room.window(104)+24,64)
        self.assertEqual(d.room.window(104)+len(d.gap.reply(99))+23,70)
        self.assertEqual(63-7*len(d.gap.reply(0)),21)
        with patch.object(d.room,'credit',return_value=dict(maximum=39,remaining=24)):
            self.assertRaises(AssertionError,d.bounds)

    def test_ack_stall(self):
        for other in range(56):
            largest = 1999//(8+other)
            self.assertTrue(d.limits(other,largest,1,1)['ack'])
            self.assertFalse(d.limits(other,largest+1,1,1)['ack'])
            # Starting at 63, alternating retirements and replacements,
            # then seven more retirements leaves 56 occupied.
            self.assertEqual(63+other-(7+other),56)
        # 56 new bytes allow an initially empty ring and a long idle gap.
        self.assertFalse(d.limits(56,1,1,1)['ack'])
        self.assertTrue(d.limits(56,1,1,1)['progress'])

    def test_empty_race(self):
        # s0=0, q0 observes empty. At s1 the service resumes, sees
        # newly published data just before s2. No retirement thereafter.
        for h in (1,200,500,875,999):
            quiet = 2000-2*h
            self.assertTrue(d.limits(0,quiet-1,h,65535)['progress'])
            self.assertFalse(d.limits(0,quiet,h,65535)['progress'])
            self.assertLess(h+quiet,2000)

    def test_no_alias(self):
        for before in (0,1,65534,65535):
            self.assertNotEqual((before+65535)&65535,before)
            self.assertEqual((before+65536)&65535,before)
        self.assertTrue(d.limits(0,1,1,65535)['progress'])
        self.assertFalse(d.limits(0,1,1,65536)['progress'])
        self.assertTrue(d.limits(0,1,1,65536)['ack'])

    def test_input_domain(self):
        for i in range(4):
            for bad in (-1,True,0.0,None):
                args = [1]*4
                args[i] = bad
                self.assertRaises(ValueError,d.limits,*args)
