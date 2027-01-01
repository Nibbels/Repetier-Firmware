import unittest

from . import early_b as e


class Prior(unittest.TestCase):
    def test_strict_boundaries(self):
        for timer in (0,493,494,596,598):
            for count in (3,4):
                limit,k = e.bound(timer=timer)[count]
                self.assertEqual(k,e.N-count)
                # Independently visit every integral CLI instant before the tail.
                for delay in (max(0,limit),max(0,limit+1)):
                    arrivals = [e.FIRST+j*640+delay for j in range(e.N)]
                    possible = []
                    for s in range(e.FG+timer,arrivals[-count]):
                        done = sum(t<=s for t in arrivals)
                        if arrivals[-count] > s and s>=e.price(done,timer=timer):
                            possible.append(s)
                    self.assertEqual(bool(possible),delay>limit)

    def test_old_period(self):
        # Even with arbitrary first flag phase, the eighth RX has a B predecessor.
        eighth = e.FIRST+7*e.FRAME
        self.assertTrue(all(phase<eighth for phase in range(1,4097)))
        self.assertGreater(4096,eighth-e.FRAME)
        self.assertEqual(e.price(8)-e.price(7),e.B+e.RX)

    def test_premises(self):
        self.assertEqual(e.check()['three'],(104,13))
        with self.assertRaises(ValueError):
            e.price(e.N)
