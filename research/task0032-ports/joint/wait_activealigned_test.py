from itertools import product
from unittest import TestCase

from joint import wait_activealigned as al
from joint.wait_activegap_test import reference


class Aligned(TestCase):
    def test_calendar(self):
        # Enumerate x and the whole waiting time between shifter and T.
        # Avoid any modular inverse formula and use separate schedules
        # for the free opening and P itself.
        for tx in (74,84):
            latest = [0]*640
            possible = set()
            for age,x in product(range(936),range(1,tx+1)):
                r = (age+x)%640
                latest[r] = max(latest[r],min(682+age,1617))
                if age+1<=236 or 42+age<=320:
                    possible.add(r)
            for r,t in enumerate(latest):
                row = al.bounds(tx,r)
                self.assertEqual(row['maxIfEarlierA'],t)
                self.assertEqual(row['needsB'],r not in possible)
                self.assertEqual(row['nextA'],min(1300,2470-(t-75)))

    def test_interleavings(self):
        for tx,recent in product((74,84),(True,False)):
            g = al.gap
            for v in g.d.BED:
                fg = g.CAP[v][:4]
                t = 1098+tx
                self.assertTrue(reference(fg,g.SLOTS,tx,t,1,1904))
                self.assertEqual(reference(fg,g.SLOTS,tx,t-1,1,1904),v!=g.GATE)
                plain = g.active.slow.openings(v,recent)
                first = tx+(1018 if recent else 1039)
                self.assertTrue(reference(plain,g.SLOTS,tx,t,first,1904))
                self.assertEqual(reference(plain,g.SLOTS,tx,t,first-1,1904),v!=g.GATE)

    def test_edges(self):
        for tx in (74,84):
            row = al.group(tx)
            self.assertEqual(row['aligned']['nextA'],1224)
            self.assertTrue(al.bounds(tx,0)['needsB'])
            self.assertFalse(al.bounds(tx,1)['needsB'])
            self.assertEqual(al.bounds(tx,126-tx)['nextA'],row['firstA'])
            self.assertLess(al.bounds(tx,127-tx)['nextA'],row['firstA'])
            self.assertLess(al.bounds(tx,295+tx)['nextA'],row['firstA'])
            self.assertGreater(al.bounds(tx,296+tx)['nextA'],row['firstA'])
        self.assertEqual(al.span(),(936,1300))

    def test_controls(self):
        for args in ((61,0),(74,640),(74,-1),(84,True),(84.,0)):
            self.assertRaises(ValueError,al.bounds,*args)
