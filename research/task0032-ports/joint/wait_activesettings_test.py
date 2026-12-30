"""Boundary controls for the active-X settings pair on Arduino #2995."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activesettings as w


class ActiveSettings(TestCase):
    def test_calendar(self):
        # Independent 16-bit subtraction with a running counter, including
        # wrap. A failed second bed check needs a valid first check.
        points = set()
        for start in (0,65532,65535):
            for d in range(65536):
                target = (start+d)%65536
                ok = [5<=(target-((start+i)%65536))%65536<=12500 for i in (2,3,4)]
                if any(a and not b for a,b in zip(ok,ok[1:])):
                    points.add(d)
        self.assertEqual(sorted(points),w.residual())
        self.assertEqual(points,{7,8})
        # Both adjacent relaxations would open another distance.
        self.assertTrue(w.s.stop.fits(6-1))
        self.assertFalse(w.s.stop.fits(6-2))
        self.assertTrue(w.s.stop.fits(9-4))
        self.assertFalse(w.s.stop.fits(9-5))

    def test_short_prefix(self):
        for tx,tail,price in ((74,483,687),(84,487,675),(84,487,687),(84,483,687)):
            for elapsed in range(tx+tail+1):
                if elapsed+712>tx+tail+price:
                    self.assertGreaterEqual(elapsed//256,2)
                    self.assertLessEqual((elapsed+152+296+255)//256,4)
        self.assertEqual(532+712,1244)
        self.assertGreater(533+712,1244)

    def test_second_check(self):
        # Without first-failure latching or without clearing hotend duty
        # the bound for a single bad check cannot be used.
        base = 712-296+24
        self.assertEqual(base+153+94,687)
        self.assertGreater(base+153+119,687)
        self.assertGreater(base+126+146,687)
        self.assertEqual(base+141+94,675)
        self.assertEqual(base+126+119,685)
        self.assertLessEqual(base+137+94,685)

    def test_wire(self):
        bounds = w.timing()
        for key,(tx,tail,fee) in dict(bedValid=(74,487,685),firstFaultOrPass=(74,483,687),
                unrestricted=(74,487,712),unrestrictedUnsplit=(74,483,712),
                bedZero=(84,487,671),hotZeroOutside=(84,487,675),
                outside=(84,487,687),outsideUnsplit=(84,483,687)).items():
            m = tx+tail+fee
            row = bounds[key]
            self.assertEqual(row['timer'],m+82+2+1)
            self.assertEqual(row['third'],max(1280,m+33+1))
            self.assertEqual(row['end'],m+14+227+740+4*82)
            self.assertLess(row['end'],row['third']+1280)
            self.assertEqual(row['selections'][:2],[m,m+84])
            self.assertLess(row['selections'][2]+33,row['third']+1280)
        self.assertEqual(bounds['bedValid']['first']+33,1279)
        self.assertEqual(bounds['bedZero']['first']+33,1275)
        self.assertEqual(bounds['firstFaultOrPass']['first']+33,1277)
        with patch.dict(w.cut.TAILS,clock=493):
            self.assertRaises(AssertionError,w.residual)

    def test_route(self):
        # A local path that calls a helper. Editing the nested edge
        # of the helper alone can bring the producer back.
        mark = w.marker.MARK
        g = {10:{12},12:{14},14:set(),20:{22},22:set(),mark:set()}
        r = {10:{1},12:{10},14:{12},20:{12},22:{20},mark:{22}}
        with patch.object(w,'ROUTES',((10,14),)):
            self.assertEqual(w.unmarked((None,g,r,{12:20})),[5])
            self.assertRaises(AssertionError,w.unmarked,(None,g,r,{12:20,22:mark}))
            self.assertRaises(AssertionError,w.unmarked,(None,g,r,{12:20,22:12}))
