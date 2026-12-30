"""Cuts at timer wrap, old PWM 254 and the only ADC publication."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxpublish as p


class Publish(TestCase):
    def test_domain(self):
        for n in (False,25463,25474,25472.0,'25472',None):
            self.assertRaises(ValueError,p.cuts,n)
        for level in (-1,4,True,2.0,None):
            self.assertRaises(ValueError,p.cuts,25472,level)
        with patch.object(p.tick,'EVERY',390):
            self.assertRaises(AssertionError,p.cuts,25472)
        with patch.object(p,'CHANNELS',(13,7,12)):
            self.assertRaises(AssertionError,p.cuts,25472)

    def test_periods(self):
        rows = [p.cuts(n) for n in range(25464,25474)]
        self.assertEqual([n for n,s in enumerate(rows,25464) if 0xe012 in s],[25467])
        self.assertEqual([n for n,s in enumerate(rows,25464) if 0xe148 in s],
                         [25466,25467,25470,25471])
        self.assertEqual([n for n,s in enumerate(rows,25464) if 0xdf24 in s],[25473])
        for s in rows:
            self.assertTrue({0xe000,0xe2da}<=s)
            for pair in ((0xe010,0xe012),(0xdf24,0xdf26),(0xe148,0xe14a),(0xe040,0xe042)):
                self.assertEqual(len(set(pair)&s),1)

    def test_publication(self):
        before,at,after = map(p.cuts,(25471,25472,25473))
        self.assertEqual(p.cuts(25472,1)-p.cuts(25472,0),{0xe000,0xe2da,0xe010})
        self.assertEqual(p.cuts(25472,2)-p.cuts(25472,1),{0xdf6e,0xdf80})
        self.assertEqual(at-p.cuts(25472,2),{0xe10a,0xe122})
        only = {0xdf6e,0xdf80,0xe10a,0xe122,0xe040}
        self.assertTrue(only<=at)
        self.assertFalse(only&(before|after))
        self.assertFalse({0xe074,0xdf6a,0xdf7c}&at)
        self.assertEqual(p.QUIET[-2:],(493,381))

    def test_prefix(self):
        for i in range(64):
            b = p.poll.calendar(i)['b']
            for r,quiet,normal in zip(b,p.QUIET[:len(b)],p.NORMAL[:len(b)],strict=True):
                self.assertLessEqual(quiet,normal)
                self.assertEqual(r['cycles']-normal,r['quiet']-quiet)
                self.assertEqual(r['quiet']-quiet,{25467:10,25472:24}.get(r['n'],16))
