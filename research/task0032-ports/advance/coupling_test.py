"""Cross-check terminal projection geometry, rate limits and roundoff."""
from itertools import product
from unittest import TestCase

from advance import coupling as c


class Coupling(TestCase):
    def test_widths(self):
        widths = c.endpoints()
        self.assertEqual(widths,{7:3,8:3,30:11,31:11,1402:11,1524:526,12191:2689})
        # Test all two-profile combinations and every possible completed
        # segment as the stationary cut. Look back through the 513 steps.
        jobs,_,_ = c.bookings.bounds()
        for first,second in product(jobs,repeat=2):
            lines = [n for n,_,_ in first[3]+second[3]]
            for stop in range(1,len(lines)):
                steps = 0
                for j in range(stop,0,-1):
                    steps += lines[j]
                    if steps>513:
                        break
                    self.assertLessEqual(min(lines[j-1:j+1]),31)

    def test_outside_window(self):
        self.assertFalse(c.applicable(32,513))
        self.assertTrue(c.applicable(32,514))
        self.assertTrue(c.applicable(31,513))
        self.assertFalse(c.applicable(1402,32))

    def test_rounding_limit(self):
        self.assertEqual(c.projection(),15064)
        self.assertEqual(c.projection(1000263),15064)
        self.assertRaises(ValueError,c.projection,1000264)

    def test_jump(self):
        # The rate difference floor((b-a)*r/a) is monotone. For each
        # side, the largest squared difference occurs at an endpoint.
        roots = pairs = largest = 0
        for a in range(1,3766):
            for delta in (-1,0,1):
                b = a+delta
                if b<1 or min(a,b)>3764:
                    continue
                pairs += 1
                roots += a+1
                for r in (0,1,a-1,a):
                    v = b*r//a
                    self.assertEqual(v-r,delta*r//a)
                    largest = max(largest,abs(v*v-r*r),abs(v*v-r*r-2*r))
        self.assertEqual((pairs,roots,largest),(11292,21272246,15059))
        self.assertLessEqual(largest,c.projection())
        self.assertEqual(largest+c.old.G,472199)
