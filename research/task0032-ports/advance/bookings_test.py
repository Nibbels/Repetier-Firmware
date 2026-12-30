"""Cross-check X44 booking potentials, rounding and handoff limits."""
from itertools import product
from math import floor
from unittest.mock import patch
import unittest

from advance import bookings as b


class BookingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs,cls.leads,cls.windows = b.bounds()

    def test_deadlines(self):
        self.assertEqual(self.windows[36],(79579,86245,
            dict(short=705128,mixed=751790,long=445154)))
        self.assertEqual(self.windows[40],(81883,88805,
            dict(short=731496,mixed=779950,long=461538)))
        for i in range(37,41):
            self.assertEqual(self.windows[i][0]-self.windows[i-1][0],9*64)
            self.assertEqual(self.windows[i][1]-self.windows[i-1][1],10*64)
            for name,l in self.leads.items():
                self.assertEqual(self.windows[i][2][name]-self.windows[i-1][2][name],(l-1)*64)

    def test_all_windows(self):
        # Directly enumerate every contiguous run spanning up to one
        # handoff, including a change to another geometry.
        for first,second in product(self.jobs,repeat=2):
            costs = [b.charge(n) for n,_,_ in first[3]+second[3]]
            prefix = [0]
            for z in costs:
                prefix.append(prefix[-1]+z)
            maximum = max(max(prefix[j:])-prefix[j] for j in range(len(prefix)))
            self.assertEqual(maximum,506708 if 'mixed' in (first[0],second[0]) else 0)

    def test_continuous_remainder(self):
        # Round the actual deltas, alternating all three profiles.
        # Keep the E step carry across changed flow and job boundaries.
        f = b.profiles.f
        carry = -.5
        observed = set()
        for m in range(33,301):
            for _,_,targets,rows in self.jobs:
                last = 0.
                for j,((_,e),(n,_,_)) in enumerate(zip(targets,rows,strict=True)):
                    digit = f((30+(m+j)%71)/100)
                    flow = f(f(m/100)*digit) if m<300 else 3.
                    w = f(f(f(e-last)*flow)*280)
                    count = floor(w+.5)
                    r = f(f(w-count)+carry)
                    adjust = (r>=.5)-(r<-.5)
                    r = f(r-adjust)
                    count += adjust
                    observed.add((n,count))
                    self.assertTrue(-.5<=r<.5 and 0<=count<n)
                    self.assertLessEqual(abs(count-w-carry+r),2**-24)
                    work = 1045*n+46*count-54 if count else 672*n
                    actual = (2860*(8388608+419431)*count)/8388608-work
                    self.assertLessEqual(actual,2958*(carry-r)+b.charge(n)/1000)
                    carry,last = r,e
        self.assertTrue({(7,3),(7,0),(8,0),(30,11),(31,11),(12191,2688)}<=observed)

    def test_reject_missing_conditions(self):
        # Removing the X credit for E-free rows, repeating just the
        # densest line, or rounding its maximum request down must fail.
        with patch.object(b,'EMPTY',0):
            self.assertRaises(ValueError,b.geometry,self.jobs[1])
        self.assertRaises(ValueError,b.clip.excess,[b.charge(7)],True)
        with patch.dict(b.CAP,{7:2625}):
            self.assertRaises(AssertionError,b.geometry,self.jobs[1])
        with patch.object(b,'PRICE',2924):
            self.assertRaises(AssertionError,b.bounds)


if __name__=='__main__':
    unittest.main()
