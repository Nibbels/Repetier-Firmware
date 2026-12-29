"""X44. Foreground capacity and boundaries for the late Z reset."""
from unittest import TestCase

from joint import wait_publish as w


class Publication(TestCase):
    def test_independent_partition(self):
        rows = w.bounds()
        for start in (-7925,-7907,-7847,-7829):
            for delay in (0,574):
                # Grant the reset call zero or its observed duration. Count
                # every remaining cycle except the mandatory occupied slots.
                free = set(range(start-1037+delay,0))
                free.difference_update(range(start,-6032))
                n = sum(t<-3090 for t in free)
                self.assertEqual(rows[1037-delay]['prefix'],dict(available=n,missing=5051-n))
                for arrival in (-5962,-2961):
                    free.difference_update(range(arrival,arrival+888))
                self.assertEqual(rows[1037-delay]['full'],dict(available=len(free),missing=5757-len(free)))

    def test_prefix_cut(self):
        for rewind in range(1038):
            row = w.budget(1037-rewind,-3090,5051)
            self.assertEqual(row['missing'],1072+rewind)
        self.assertEqual(w.budget(2109,-3090,5051)['missing'],0)
        self.assertLess(w.budget(2110,-3090,5051)['missing'],0)

    def test_full_cut(self):
        self.assertEqual(w.budget(1037,0,5757,waits=(888,888))['missing'],464)
        self.assertEqual(w.budget(1037,0,5757,waits=(656,656))['missing'],0)
        self.assertLess(w.budget(1037,0,5757,waits=(888,))['missing'],0)
        self.assertGreater(w.budget(463,0,5757,waits=(1040,1040))['missing'],1038)

    def test_values_are_possible_separately(self):
        local = w.gate.mesh.shape(-340,1000,640,340)
        self.assertEqual([local+w.gate.mesh.offset(s,-10) for s in (254,252,0)],[3,0,-322])
        self.assertGreater(463,49)
        self.assertEqual(divmod(21*w.RATIO,1<<23),(1,419422))

    def test_bad_windows(self):
        for before,end,own,waits in ((-1,0,5757,()),(True,0,5757,()),(0,0,0,()),
                                    (0,-6033,5051,()),(0,0,5757,(0,)),(0,0,5757,(6033,))):
            with self.assertRaises(ValueError):
                w.budget(before,end,own,waits=waits)
