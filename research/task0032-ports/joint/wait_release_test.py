"""X44. Rounding, stationary exit and inverse Timer0 grid checks."""
from itertools import product
from unittest import TestCase

from joint import wait_release as w


class Release(TestCase):
    def test_rounding(self):
        for rate in range(w.SPEED+1):
            for gain in range(w.GAIN+1):
                value = rate*gain
                for old,p in ((0,-1),(1,0),(2,-1),(2,0),(3,1),(34,0)):
                    h = w.lead(value,old,p)
                    self.assertLessEqual(h,2)
                    if h==2:
                        self.assertLessEqual(p+h-old,0)
                        self.assertGreaterEqual(old,2)
        self.assertEqual(w.lead(65536,2,0),1)
        self.assertEqual(w.lead(65537,2,0),2)
        self.assertEqual(w.lead(65537,2,1),1)
        self.assertEqual(w.lead(131072,1,1),2)

    def test_unmatched(self):
        # If any reverse pulse follows the interior publication,
        # direction already matches and stays that way. Otherwise
        # only an idle timer or an ineligible singleton can persist.
        pairs = set()
        for old,p,value in product(range(35),range(-37,5),(0,1,65536,65537)):
            h = w.lead(value,old,p)
            after = p+h-old
            q = after-h
            if q not in (-3,-2):
                continue
            self.assertLessEqual(after,0)
            if after>=-1:
                pairs.add((q,h,after))
        self.assertEqual(sorted(pairs),sorted(w.stopped()['held']))

    def test_inverse(self):
        cuts = w.predecessors()
        for k,op in product((15,16),('P','D')):
            flags = set(cuts['targets'+str(k)].values())
            lo,hi = cuts['at'+str(k)][op]
            # Enumerate both endpoint directions at each integer CPU
            # time including values outside the predicted interval.
            times = set()
            for t in range(-12000,0):
                for adjust in (-1,0,1):
                    sample = t+(184 if op=='P' else 136)+adjust
                    due = sample-sample%64+(38 if op=='P' else 42)*64
                    if due in flags:
                        times.add(t)
            self.assertTrue(times<=set(range(lo,hi+1)))
            self.assertEqual(min(times),lo)
            self.assertEqual(max(times),hi)
            self.assertLess(hi,w.span.MATCHES[k])

    def test_old_ocr(self):
        old = w.predecessors()['targets15']
        self.assertEqual(set(old),set(range(126,146)))
        self.assertLess(-5962+430,min(old.values()))
        self.assertLessEqual(max(old.values()),-4280)
        self.assertLess(min(w.span.slots(min(old.values())-64,15,14)),-5113)
        self.assertGreater(max(old.values())+64,-4280)

    def test_remaining(self):
        a = w.bounds()
        self.assertEqual(a['remaining'],{12:[],13:[],14:[],15:[(3,2)],16:[(2,1),(3,1)]})
        self.assertEqual(a['stopped']['last']-a['stopped']['settle'],20864)
        self.assertIn(184,a['prior']['targets16'])

    def test_reject(self):
        self.assertRaises(ValueError,w.older,[],'P')
        self.assertRaises(ValueError,w.older,[-64],'W')
        self.assertRaises(ValueError,w.older,[-65],'D')
