"""X44 short histories. Compare both positions of a pair and start modes."""
from itertools import product
from unittest import TestCase

from joint import wait_span as w


class Span(TestCase):
    def test_tables(self):
        r = w.bounds()
        self.assertEqual(r['shortFrom14'],{
            12:[],13:['WDPP-36','WDPP-40'],14:['DPP-0'],
            15:['DP-0','PP-0','DPP-0'],16:['P-0','PP-0']})
        self.assertEqual(sum(map(len,r['shortFrom15'].values())),11)
        self.assertEqual(sum(map(len,r['fresh'].values())),0)

    def test_first_or_second(self):
        for k,state in product(w.MATCHES,w.STATES):
            n,d,a = state
            r = w.row(k,state)
            self.assertEqual(len(r['pulses']),n-1)
            if n==3:
                self.assertEqual(r['pulses'][0],w.row(k,(2,d,a))['pulses'][0])
            self.assertEqual(r['open'],any(p['earliest']<=-1720 and p['latest']>=-1785
                                           for p in r['pulses']))
        for k,change in ((15,True),(16,False)):
            r = w.row(k,(3,change,0))
            self.assertEqual([p['reason'] for p in r['pulses']],['open','late'])

    def test_origin(self):
        # The prepared pulse from the continuous controller slice remains possible.
        old = w.targets()
        self.assertEqual(old[184],-1792)
        self.assertIn(-1733,range(w.START,w.STOP+1))
        self.assertTrue(w.row(16,(2,False,0))['open'])
        self.assertFalse(w.row(16,(2,False,0),fresh=True)['open'])
        self.assertGreater(old[184]-w.MATCHES[16],192)

    def test_grid(self):
        flags = {}
        for counter in range(256):
            for tick in range(-256,0):
                if (213+tick-1)%256==counter and -2961+430<64*tick<=-1720:
                    flags[counter] = 64*tick
        self.assertEqual(flags,w.targets())
        self.assertEqual(sorted(flags),list(range(173,186)))

    def test_fresh(self):
        narrow = w.table(fresh=True)
        self.assertEqual(sum(map(len,narrow.values())),20)
        self.assertEqual(w.opened(w.table(fresh=True,short=15))[14],['DPP-0'])
        for k,cols in narrow.items():
            for case in cols.values():
                for p in case['pulses']:
                    self.assertLessEqual(p['trace'][0][1],w.MATCHES[k]+192)
                    self.assertLessEqual(p['latest'],w.table()[k][p['word']+'-0']['pulses'][-1]['latest'])

    def test_windows(self):
        for k,m in w.MATCHES.items():
            self.assertNotEqual((m+430)%64,0)
            for flag in range(m-500,m+430):
                cutoff = next(w.slots(flag,k,14))
                # Try all initial RX/TX, foreground and first-slot ties
                # at the two extremes of the applicable delay bounds.
                rest = 82 if k>=15 else 111
                fg = 163 if k>=14 else 381
                for a,g in product((0,rest),(0,fg)):
                    first = m+a+g+165
                    self.assertLessEqual(first,cutoff)
                    if first<=flag:
                        self.assertLessEqual(flag+rest+197,cutoff)

    def test_previous_b(self):
        m = w.MATCHES[14]
        for flag in range(m-600,m+165):
            allowed = next(w.slots(flag,13,14))
            # The B selection cannot be after either the flag or the
            # Timer1 match. Include a tie at both boundaries.
            self.assertGreaterEqual(allowed,max(m+111,min(m,flag)+423)+163+165)
        self.assertEqual(next(w.slots(m-313,13,14)),m+111+163+165)

    def test_reject(self):
        for k,n,d,a in ((11,2,True,0),(17,2,True,0),(14,1,False,0),(15,3,True,37)):
            self.assertRaises(ValueError,w.classify,k,n,d,a)
        self.assertRaises(ValueError,w.classify,15,2,True,36,fresh=True)
        self.assertRaises(ValueError,w.classify,13,3,False,0,short=13)
