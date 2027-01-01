"""Cross-check the shared-return bound by actually distributing each return."""
from itertools import product
import unittest
from unittest.mock import patch

from parallel.d import tail_shared as s, wrap_early_test

CASES = (
    (16,0,12288,992,11601,11612),
    (16,1,12288,992,12228,12256),
    (18,0,12288,1132,11502,11514),
    (18,1,12288,1132,12120,12146),
    (29,0,8192,992,8182,8196),
)


class SharedTests(unittest.TestCase):
    def setUp(self):
        fixture = wrap_early_test.EarlyTests()
        fixture.setUp()
        self.proof = fixture.proof
        self.clocks = {'samples':[101,175,119], 'body':113}

    def test_return_allocation(self):
        raw, switched, fg, frag, pre, suf = self.proof
        for ticks, older, h, price, peak, separate in CASES:
            result = s.window(self.proof, self.clocks, ticks, h, older, price, 632)
            base = s.rx._parts(self.proof, self.clocks, ticks, h, older, price, 632)
            self.assertEqual((peak,peak+86,separate),
                             (result['selection'], result['reti'], result['independent']))
            self.assertLess(peak, h)
            for row, initial in zip(result['rows'],base['rows'],strict=True):
                m, j = row['m'], initial['j']
                fixed = base['common'] + m*400
                for curve, arm, extra, key in ((fg,2,404,'regular'),(switched,0,j*306,'switch')):
                    total = base['free'] + 1 + m + arm + len(base['rivals'])
                    # Assign r to Timer1 and every remaining return to
                    # foreground. At most one extra open old instruction.
                    high = 0
                    for r in range(3*m,total+1):
                        f = 1+total-r+1+m+(1 if arm else j)
                        self.assertLessEqual(f,23)
                        for fresh in product(range(3,(row['fresh'] or 3)+1),repeat=m):
                            if sum(fresh)>r:
                                continue
                            old = min(row['old'],1+r-sum(fresh))
                            high = max(high, fixed+extra+curve[f]+suf[old]+sum(pre[i] for i in fresh))
                    self.assertEqual(high,row[key],(ticks,older,m,key))

    def test_independent_selection_gaps(self):
        # Reproduce the two local counts of the critical 16-tick pair
        # from selection-to-selection gaps even without the RETI proof.
        frag, pre = self.proof[3:5]
        for n, cpu, rivals in ((4,frag[6],992),(5,pre[8],992+2*632)):
            self.assertLess(6+cpu+rivals+(n-1)*236,1190+(n-2)*1264)
        events = [992,632,632,87,86]
        self.assertEqual(s.local_limits(self.proof,events,2,10,1041),(6,8))
        # Neither equality allows discarding an opening.
        tight = [list(c) for c in self.proof]
        tight[3][7] = 3*1041-6-992
        tight[4][8] = 4*1041-6-992-2*632
        self.assertEqual(s.local_limits(tight,events,2,10,1041),(7,9))

    def test_external_arm_before_fresh_entry(self):
        # Exclude an earlier arm from the local count, then even
        # charge its full 262 once again in the elapsed time.
        original = s.local_limits
        for bonus in (0,262):
            def external(proof, events, passes, free, after):
                old, fresh = original(proof, events, passes, free, after)
                if passes:
                    count = len(events)-2*(passes-1)
                    fresh = next((k-1 for k in range(4,24)
                                  if 6+bonus+sum(events[:count])+proof[4][k-1] <
                                     (k-count-3)*after), 23)
                return old, fresh
            with patch.object(s,'local_limits',external):
                for ticks, older, h, price, peak, _ in CASES:
                    row = s.window(self.proof,self.clocks,ticks,h,older,price,632)
                    if bonus and not older:
                        peak = {16:11618,18:11520,29:8182}[ticks]
                    self.assertEqual(row['selection'],peak)

    def test_first_open_horizon(self):
        def selected(i,price):
            return s.window(self.proof,self.clocks,i,8192,0,price,632)['selection']
        self.assertEqual(selected(29,1001),8191)
        with self.assertRaisesRegex(ValueError,'horizon'):
            selected(29,1002)
        with self.assertRaisesRegex(ValueError,'horizon'):
            selected(28,992)
        with self.assertRaisesRegex(ValueError,'separation'):
            s.local_limits(self.proof,[1132,632,87],1,4,1105)
        with self.assertRaisesRegex(ValueError,'open count'):
            s.split(self.proof,1,5,6,24,7,self.proof[2])
