from unittest import TestCase

from joint import wait_activesize as s


class MotionSize(TestCase):
    def test_grid(self):
        xs = s.job.moves()
        self.assertEqual(s.lengths(xs),{1402:1,30:133,31:122})
        self.assertEqual(sum(abs(a-b) for a,b in zip(xs,xs[1:])),9174)
        same = [(i,j) for i,a in enumerate(xs) for j,b in enumerate(xs) if i<j and a==b]
        self.assertEqual(same,[(0,47)])
        self.assertEqual(min(abs(a-b) for a in xs for b in xs if a!=b),30)
        for v in (xs[:-1],xs[:2]+(31,)+xs[3:],xs[:2]+(30,)+xs[3:],
                  xs[:3]+(91.0,)+xs[4:],xs[:3]+(61,)+xs[4:]):
            self.assertRaises(ValueError,s.lengths,v)

    def test_rates(self):
        for n in (30,31,1402):
            self.assertEqual(s.speed(n),26)
            for occupancy in range(40):
                for rate in (1,19,20,209,210,239,240,31250):
                    peak = max(rate,n*8)
                    if occupancy<14:
                        peak -= peak//8
                    elif occupancy>=32:
                        peak += peak//8
                    self.assertGreaterEqual(peak,s.speed(n))
        for n in (True,30.0,0,1,29,32):
            self.assertRaises(ValueError,s.speed,n)
