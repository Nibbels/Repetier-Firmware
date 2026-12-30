"""Independent boundary checks for the three broad active-X shutdown cases."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activecut as c


class ActiveCut(TestCase):
    def test_pre_cli(self):
        for tx in (74,84):
            report = c.before(tx)
            self.assertEqual(report['openTwoClocksEarlier'],4*tx-8)
            self.assertEqual(report['thirdRead'],tx+2391)
            self.assertTrue(all(v<1280 for v in report['shortReturns'].values()))
            self.assertEqual(report['earliestAForIN'],tx+503)
            self.assertEqual(max(report['shortWithOneA'].values()),tx+1010)
            # Use only the length to the eighth opportunity and the total
            # old interrupt budget, independent of the order enumeration.
            last = tx+501+1+795+12+740+149
            for i,t in enumerate(report['selections'][2:],2):
                self.assertLessEqual(t,last+82*i)
                self.assertLess(last+82*i+33,(i+2)*640)
            self.assertLess(last+5*82,3200)

    def test_no_terminal_shortcut(self):
        with patch.object(c.term,'TICKS',175):
            self.assertRaises(AssertionError,c.before,84)
        with patch.object(c.term,'COMMON',c.term.COMMON^1):
            self.assertRaises(AssertionError,c.before,74)

    def test_probe_bound(self):
        for tx in (74,84):
            data = c.clock(tx)
            t = data['floor']
            for counter in range(data['counter']+1):
                lim = c.resume.bound(c.END,t,counter)
                b = data['agePlusCounter']-counter
                self.assertEqual(lim['maxAge'],b)
                self.assertEqual(c.resume.first(3000,6002-b),counter+t+4)
                self.assertLess(c.resume.first(3000,6002-b-1),counter+t+4)
                self.assertLessEqual(max(0,b+counter+tx+501+4),5122)
            self.assertEqual(c.resume.bound(c.END,t,counter+1)['minOrder'],3001)

    def test_all_direct_masks(self):
        for tx in (74,84):
            models = c.scenarios(tx)
            for name,tail in c.TAILS.items():
                for reason,values in models[name].items():
                    i = c.REASONS.index(reason)
                    for key,(h,dms,e1,e2) in c.s.MODES.items():
                        if 'Long' in key:
                            self.assertNotIn(key,values)
                            continue
                        f1 = (234,240,241,317)[i]+h+3*dms+e1+e2
                        self.assertEqual(key in values,tx+tail+f1+33<1280)
                        if key in values:
                            pc = c.CLI if i else c.SET
                            final = c.continuous(tx,tail,f1,pc)[2]
                            self.assertLess(final,1455)
                            self.assertLess(final+82,1920)

    def test_one_clock_and_heatwait(self):
        self.assertEqual(c.continuous(74,483,689,c.CLI),[1246,1329,1412])
        self.assertIsNone(c.continuous(74,483,690,c.CLI))
        self.assertIsNone(c.continuous(84,483,689,c.CLI))
        self.assertIsNone(c.continuous(74,487,689,c.CLI))
        self.assertIsNone(c.continuous(84,483,754,c.CLI))
        self.assertEqual(c.continuous(84,483,678,c.CLI)[0]+33,1278)
        self.assertEqual(c.continuous(84,359,795,c.CLI)[0]+33,1271)
        self.assertEqual(c.continuous(84,501,659,c.SET)[0]+33,1277)

    def test_input(self):
        for bad in (True,73,74.,85,None):
            self.assertRaises(ValueError,c.clock,bad)
        for args in ((84,482,712,c.SET),(74,501,713,c.SET),
                     (84,359,796,c.CLI),(84,501,0,c.CLI),(74,501,1,c.IN)):
            self.assertRaises(ValueError,c.continuous,*args)
