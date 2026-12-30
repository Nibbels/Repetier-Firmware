"""Independent feasible-count search with absolute horizons and no iteration."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activequiet as quiet


def feasible(depth,own,old):
    # No priority assumptions. A simultaneous initial A, three old RX,
    # and empty UART shift register are all permitted.
    for a in range(depth+1):
        for p in range(depth-a+1):
            for r in range(depth-a-p+1):
                end = own+233*a+84*p+82*r
                if a and (a-1)*2470>end:
                    continue
                if p and 42+(p-1)*640>end:
                    continue
                if r>old and 1+(r-old)*640>end+84:
                    continue
                yield end,a,p,r


class Quiet(TestCase):
    def test_calendar(self):
        for n,ticks in ((24,42),(25,44),(94,177),(95,179)):
            for pending in (2,3):
                cap = quiet.limit(n,ticks,pending)
                rows = list(feasible(n,ticks,pending))
                self.assertEqual(list(map(max,zip(*rows))),[cap['iterations'][-1],1,2,pending+1])
                # The earlier TX and the free opening are clear of old RX.
                clean = list(feasible(n,ticks,0))
                self.assertFalse(any(p>=2 for _,a,p,r in clean))
                self.assertLess(max(t for t,a,p,r in clean if p==1),640)
                self.assertEqual(cap['excluded'],n-3-pending)

    def test_every_shorter_suffix(self):
        for n in range(1,96):
            for old in (2,3):
                for ticks in range(n,180):
                    data = quiet.limit(n,ticks,old)
                    self.assertLessEqual(data['reserve'],old+3)
                    self.assertLessEqual(data['two'],662)
                    self.assertLessEqual(data['free'],578)

    def test_last_write(self):
        self.assertEqual(quiet.limit(95,179,3)['iterations'],[22314,8483,3599,1805,1074,908])
        # Without the clear-receiver premise, the relaxed counting
        # constraints would indeed permit an additional earlier TX.
        self.assertIn((908,1,2,4),feasible(95,179,3))
        self.assertNotIn((662,1,2,1),feasible(95,179,0))

    def test_guards(self):
        for args in ((96,179,3),(95,180,3),(95,179,4),(25,22,3),(True,42,3),(0,0,2)):
            self.assertRaises(ValueError,quiet.limit,*args)
        with patch.object(quiet,'WRITE',41):
            self.assertRaises(AssertionError,quiet.limit,95,179,3)
