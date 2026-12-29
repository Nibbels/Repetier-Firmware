"""Cross-check the E window bound and both directions independently."""
from itertools import product
import unittest

from joint import step_capacity_flow as f


def exhaustive(lines,repeat):
    # Generate bookings using a Bresenham accumulator rather than floor.
    # Enumerate every subwindow of at most two complete periods.
    times = []
    tick = 0
    for _ in range(2 if repeat else 1):
        for h,n,e,rate in lines:
            if not e:
                continue
            left = 0
            for index in range(n):
                left -= abs(e)
                if left<0:
                    left += n
                    times.append((tick,h,e//abs(e),rate))
                tick += h if index<n-1 else h-54
    out = []
    for sign in (1,-1):
        if not any(s==sign for _,_,s,_ in times):
            out.append(0)
            continue
        peak = 0
        for i,(start,work,_,_) in enumerate(times):
            claimed = 0
            for t,_,s,cap in times[i:]:
                claimed += sign*s*f.UNIT+(cap if s==sign else 0)
                units = (claimed+f.UNIT-1)*6458+(19585+work-(t-start))*f.UNIT
                peak = max(peak,1+units//(6458*f.UNIT))
        out.append(peak)
    return tuple(out)


class Windows(unittest.TestCase):
    def test_integer_cutoff(self):
        for h,n,r,expected in ((989,7,419431,5),(989,14,1<<23,5),
                              (855,8,419431,6),(855,16,1<<23,5)):
            self.assertEqual(f.unlimited(h,n,r)['upper'],expected)
            self.assertRaises(ValueError,f.unlimited,h,n-1,r)
            peak = 0
            amount = 0
            carry = f.UNIT-1
            clocks = -h
            for _ in range(100000):
                extra,carry = divmod(carry+r,f.UNIT)
                amount += 1+extra
                pulses = max(0,(clocks-19585+6457)//6458)
                peak = max(peak,1+amount-pulses)
                clocks += n*h-54
            self.assertEqual(peak,expected)
        # Without subtracting pulse time both AUTO rows fail the slope.
        self.assertLess(7*989-54,6666*(1+419431/f.UNIT))
        self.assertLess(8*855-54,6666*(1+419431/f.UNIT))

    def test_order_and_wrap(self):
        pool = [(989,14,2,419431),(855,7,-1,0),(855,5,4,0),
                (989,6,-5,1<<23),(855,49,1,1<<23),(855,37,0,0)]
        for lines in product(pool,repeat=3):
            self.assertEqual(f.weighted(lines),exhaustive(lines,False))
            # Add enough sparse work to cover even the two densest lines.
            regular = lines+((855,512,1,0),)
            self.assertEqual(f.weighted(regular,repeat=True),exhaustive(regular,True))
        self.assertEqual(f.weighted([(989,28,4,419431),(855,12,-12,419431),
                                    (855,320,8,419431)],repeat=True),(6,16))

    def test_controls(self):
        for h,n,e,r in ((990,7,1,0),(989,0,0,0),(989,1,2,0),(855,8,-9,0),
                        (855,1,1,1+(1<<23)),(989,7,1,-1),(989,7,1.0,0)):
            self.assertRaises(ValueError,f.weighted,[(h,n,e,r)])
        self.assertRaises(ValueError,f.weighted,[],repeat=-1)
        for e in (-1,1):
            self.assertRaises(ValueError,f.weighted,[(855,1,e,0)],repeat=True)
            self.assertGreater(max(f.weighted([(855,1,e,0)]*20000)),16382)
        self.assertEqual(f.weighted([(855,7,0,0)]),(0,0))


if __name__=='__main__':
    unittest.main()
