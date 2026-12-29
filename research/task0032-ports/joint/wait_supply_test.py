"""Cross-check age arithmetic independently of the four program archives."""
from itertools import product
from unittest import TestCase
from unittest.mock import patch
from joint import wait_supply as s


class Supply(TestCase):
    def test_deadline(self):
        row = s.conditions()
        self.assertEqual((row['adjacent'],row['age']),(2816,11974))
        self.assertEqual((row['margin'],row['bedMargin'],row['relaxedMargin']),(817,236,330))
        for j,t,x in product(range(22),s.shifts.S,s.shifts.X):
            n20_end = t+x-j*640
            self.assertLessEqual(n20_end-640-22*640,row['left'])
            self.assertGreater(t+x-4*640,row['cut'])

    def test_interrupt_counts(self):
        self.assertEqual(s.mandatory(),(1501,2207))
        self.assertEqual(4*74+5*82+1038+231+232,2207)
        for t in range(640):
            new = len(range(t,s.AGE+1,640))
            self.assertLessEqual(1+(3 if t>=608 else 2)+new,22)
        self.assertGreater(5*2470-231,s.AGE)

    def test_stalls(self):
        row = s.conditions()
        # Assign every long interval to a possible first and last
        # timer. Keep all four upper bounds even for repeated starts.
        for k in range(5):
            best = 0
            for starts in product(range(5),repeat=k):
                charged = {n for n in starts if n<4}
                remaining = 4-len(charged)
                bound = 1042*len(charged)+433*min(remaining,k)
                best = max(best,min(bound,k*1310))
            rest = (7-k)*640+74*k+5*(k+36)+214+184+1155+1131+85+1804
            self.assertEqual(row['early'][k],rest+best)
        self.assertEqual([x-y for x,y in zip(row['bed'],row['early'])],[581]*8)

    def test_extra_character(self):
        self.assertLess(max(s.early(k,chars=8) for k in range(9)),s.AGE)
        self.assertGreater(max(s.early(k,chars=8,excess=795) for k in range(9)),s.AGE)
        self.assertGreater(max(s.early(k,chars=9) for k in range(10)),s.AGE)
        self.assertEqual(s.early(4,excess=795+236),s.AGE)

    def test_path(self):
        self.assertEqual(set(s.PATHS),{'solo','dualHotend','dualBed'})
        for cls,index,own,missing in s.PATHS.values():
            self.assertTrue(index<cls.channels)
            for duration,uncovered in zip(own,missing,strict=True):
                self.assertGreater(duration-993+66*uncovered,s.AGE)
        self.assertLessEqual(381+423,163+691)
        self.assertGreater(381+691,163+691)

    def test_hypotheses(self):
        for key,value in (('O',111),('A',232),('RX',83)):
            with patch.object(s.counts,key,value):
                with self.assertRaises(AssertionError):
                    s.conditions()
        for k in (-1,8,1.5,False):
            with self.assertRaises(ValueError):
                s.early(k)
