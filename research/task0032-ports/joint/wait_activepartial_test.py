"""Timer carry, fractional rollover, splits and ring races."""
from unittest import TestCase
from joint import wait_activepartial as p


class Partial(TestCase):
    def test_clock(self):
        for length in (10,14,22,96):
            row = p.budget(length)
            for delta in (0,1):
                ticks = row['firstEnd']+row['tail']+delta
                n = 1+len(range(0,ticks+1,16384))
                worst = 0
                for start in range(125):
                    r,ms = start,0
                    for _ in range(n):
                        r += 3
                        ms += 1
                        if r>=125:
                            r -= 125
                            ms += 1
                    worst = max(worst,ms)
                self.assertEqual(p.millis(ticks),worst)
                self.assertEqual(worst,200+delta)
        self.assertEqual(p.budget(22),dict(firstEnd=3163694,tail=14801,positiveMs=197))

    def test_parts(self):
        self.assertEqual(p.splits()['partitions'],256*2**21+2*2**9+2**13)
        for size in (10,14,22):
            for used in range(1,size):
                self.assertLessEqual(used*640+1279+82,p.budget(size)['tail'])
        self.assertGreater(21*641+1279+82,p.budget(22)['tail'])

    def test_head(self):
        # Publishing after the head snapshot cannot undo a prior
        # inequality with the single reader's unchanged tail.
        for tail in range(256):
            for n in range(256):
                head = (tail+n)%256
                self.assertEqual(head==tail,n==0)
                if n<255:
                    self.assertNotEqual((head+1)%256,tail)

    def test_domain(self):
        for bad in (0,1,-1,97,True,22.0):
            self.assertRaises(ValueError,p.budget,bad)
        self.assertRaises(ValueError,p.millis,-1)
