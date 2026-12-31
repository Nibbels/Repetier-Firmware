import unittest
from joint import wait_rxfork253 as check


class Window(unittest.TestCase):
    def window(self,wait=31205422,credit=31274503,prior=31599255,first=31631047):
        return check.timing(wait,credit,prior,first,11600,1399)

    def test_reference(self):
        w=self.window()
        self.assertEqual((w['active'],w['step'],w['margin']),(31605426,31652765,6359))

    def test_both_ends(self):
        lo,hi=self.window()['firstRange']
        self.assertEqual(self.window(first=hi)['margin'],1)
        self.window(first=lo)
        for t in (lo-1,hi+1):
            with self.assertRaises(ValueError):
                self.window(first=t)

    def test_late_credit_or_reads(self):
        with self.assertRaises(ValueError):
            self.window(credit=31205422+300003)
        with self.assertRaises(ValueError):
            self.window(prior=31605426)

    def test_wait(self):
        for t in (31203000,31215500):
            self.window(wait=t)
        for t in (31202999,31215501):
            with self.assertRaises(ValueError):
                self.window(wait=t)


class Envelope(unittest.TestCase):
    def test_one_cycle_pair(self):
        # Only one t has both the old B and the new overflow at rank 0.
        t=31630789
        dates=([(1,t-1317,339)],[(2,t+1246,80)])
        clock=dict(compb=1317,overflow=1399,wide=[225,227,229,231,233,235,239])
        env=check.envelope(31274503,31599255,31631047,11600,dates,clock)
        self.assertEqual(env['byRun'],[765,849,933])
        self.assertEqual(env['perWait'],18340)
        self.assertEqual(env['common'],[31629144,31634983])
        self.assertEqual(env['union'],[31616644,31647483])

    def test_universal_guard(self):
        # Valid for the observed wait only. Reject the generalization.
        self.assertGreater(check.timing(31205422,31274503,31599255,31620000,11600,1399)['margin'],0)
        with self.assertRaises(ValueError):
            check.envelope(31274503,31599255,31620000,11600,([],[]),dict(compb=1317,overflow=1399))
