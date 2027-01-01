"""Timer geometry, nested insertion orders and strict COMPA exclusion."""
from itertools import permutations
import unittest
from parallel.d import x_gap as x


class GapTests(unittest.TestCase):
    def test_limit(self):
        results = x.check()['results']
        self.assertEqual([r['reti'] for r in results.values()],
                         [[2868,3085],[2709,2926],[2660,2877],[2501,2718]])
        self.assertEqual(x.bound(grant=588)['margin'],1)
        with self.assertRaisesRegex(ValueError,'second autonomous'):
            x.bound(grant=589)
        with self.assertRaisesRegex(ValueError,'new B'):
            x.bound(tail=2000)

    def test_insert(self):
        for slots in (x.WIDE,x.REGULAR):
            limits = x.bound(slots)['afterOld']
            for j in (0,1):
                times = []
                for a in ((),(262,)):
                    for bo in ((),(837,),(85,),(728,85)):
                        for paid in permutations(a+bo+(82,)*j):
                            t = 537
                            for h,cost in enumerate(paid):
                                times.append(t+sum(paid[h:])+slots[len(paid)-h])
                                t += cost+2
                            times.extend((t,t+slots[0]))
                self.assertEqual(max(times),limits[j])

    def test_geometry(self):
        # Reconstruct next B independently, starting at an overflow.
        rows = []
        for elapsed in range(16384):
            b = next(d for d in (64,4160,8256,12352,16448) if d>elapsed)
            rows.append((16384-elapsed,b-elapsed,((b-64)//4096)%4))
        self.assertEqual(rows[::-1],list(x.first_e.geometry()))
        for w,b,index in rows:
            if max(w,b)<=3055:
                self.assertEqual((b-w,index),(64,0))

    def test_bad_inputs(self):
        for values in ((1,2,3),(1,3,2,4,5),(-1,1,1,1,1),(True,1,1,1,1)):
            with self.assertRaises(ValueError):
                x.bound(values)
