"""Reopen all common phases for the last ordered A/B pair."""
import unittest
from joint import later_pwm as pwm
from joint.later_again_test import example, peer


class Pwm(unittest.TestCase):
    def test_deadline(self):
        for price in (74,84):
            self.assertEqual(pwm.deadline(price,2217,693,4),(1295,1880))
            for top,body,k in ((2218,693,4),(2217,694,4),(2217,693,3)):
                with self.assertRaises(AssertionError):
                    pwm.deadline(price,top,body,k)

    def test_bound(self):
        for price in (74,84):
            data = peer(price)
            data['sites']['0xec26']['own'] = 693
            data['offerBounds'] = {'0xec26':{'lastWithA':{'maxElapsed':2217}}}
            report = pwm.qualify(example(price),{},data)
            self.assertEqual(report['requiredA'],1154+price)
            self.assertEqual(report['requiredWithoutB'],1289+price)
            self.assertEqual(report['phasesWithB'],8868)

    def test_grid(self):
        # A previous B flag after the previous TX fixes the *next*
        # flag exactly, including the oldest possible flag at +1.
        legal = {4096-(t-first) for t in range(1,2218) for first in (1,t)}
        mask = pwm.phase.FULL & ~pwm.phase.visible(2,1879)
        self.assertEqual(legal,set(range(1880,4097)))
        for p in range(1,16385):
            self.assertEqual(bool(mask & (1<<(p-1))),1+(p+63)%4096 in legal)


if __name__=='__main__':
    unittest.main()
