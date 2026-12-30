from copy import deepcopy
import unittest

from joint import wait_activesample as sample


class Compare(unittest.TestCase):
    def curve(self,c,d=3146):
        def row(t,pc):
            return [t,pc,c+t,61001-c-t,2000,15,-5,-5,d,0,int(not t),False,0]
        a = row(0,0xe802)
        tail = [row(t,p) for t,p in zip((100,112,114,117),(0xe83c,0xe854,0xe858,0xe862))]
        top = max(d if d<65280 else 32768,c+228)
        tail[1][9] = top
        for r in tail[2:]:
            r[3] = top+1-c-r[0]
        return a,tail

    def test_compare_and_admission_are_distinct(self):
        for c,d,want in ((2916,3146,(231,False)),(3000,3146,(229,True)),(1200,65280,(31569,False))):
            self.assertEqual(sample.deadline(*self.curve(c,d)),want)

    def test_reject_unmatched_or_changed_return(self):
        a,b = self.curve(2916)
        for j,k in ((0,6),(0,1),(1,9),(2,3),(3,2),(3,10)):
            bad = deepcopy(b)
            bad[j][k] += 1
            with self.assertRaises(ValueError):
                sample.deadline(a,bad)
        a[7] += 1
        with self.assertRaises(ValueError):
            sample.deadline(a,b)

    def test_bad_trace(self):
        with self.assertRaises(ValueError):
            sample.offer.actual.load(__file__,sample.PINS[275])
