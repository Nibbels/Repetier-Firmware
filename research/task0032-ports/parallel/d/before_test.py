"""Independent boundary checks for the final stationary Timer1."""
from itertools import product
from unittest import TestCase
from parallel.d import before


class LastPulse(TestCase):
    def test_strict_starts(self):
        bounds = before.timing(71,36,25,235,207,before.ENDS)
        cuts = [(a, b) for a,b in product((71,96,194), (25,28))]
        for key, index in (('firstStart',0), ('fixedQueueStart',1)):
            earliest = bounds[key]
            def safe(start):
                return all(start + 640 > (-a-36-b, -b)[index] for a,b in cuts)
            self.assertTrue(safe(earliest))
            self.assertFalse(safe(earliest-1))
        self.assertEqual((bounds['firstStart'],bounds['fixedQueueStart']), (-771,-664))

    def test_one_sided_divergence(self):
        b = before.timing(71,36,25,235,207,before.ENDS)
        # A first different dispatch spends positive cycles at one of
        # these original open sites. No upper bound on later nesting needed.
        places = (0,2,4,6,11,12,13,18,20,22,23,25,26,28,29,31,36)
        for word, own, i in product((25,28), (235,237,247,249), places):
            for completion in range(-131,241):
                site = completion + 66 + (36-i) + word + own + 207
                self.assertGreaterEqual(site,b['earliestSite'])
                self.assertGreater(site,max(before.ENDS.values())-231)
        self.assertEqual(b['earliestSite'],336)
        self.assertEqual(b['fromResume'],503)

    def test_counterexamples(self):
        # Even equality is rejected. Raising the deadline by one breaks
        # the bound, without asserting a real execution at that deadline.
        def prove(flag):
            return before.timing(71,36,25,235,207,{'late':flag+231})
        self.assertEqual(prove(335)['lastOriginalFlag'],335)
        self.assertRaises(ValueError,prove,336)
        self.assertRaises(ValueError,before.timing,71,36,25,235,111,before.ENDS)

    def test_fresh_arm(self):
        # For a masked A, old OCR0A distance 0/1 is retained, else
        # program 2 with zero incoming cooldown. Count from the IN.
        flags = [phase + 64*(delta if delta < 2 else 2) + 1
                 for phase,delta in product(range(1,65),range(256))]
        self.assertEqual(max(flags),193)
        self.assertLess(max(flags),36+25+235)
        # A nonzero pre-existing cooldown of 36 permits a later flag.
        self.assertGreater(37*64+1,503)
