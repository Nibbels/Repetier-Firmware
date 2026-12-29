"""Arithmetic and curve controls for the X44 warm-up return."""
import unittest

from joint import wait_level as z


def services(autonomous):
    # Give all local clocks to the first service and leave every order
    # open. The next B after one carry needs a whole grid period.
    states = {(0,0,338+4)}
    for _ in range(11):
        more = set()
        for a,b,t in states:
            more.add((a,b,t+111))
            if not autonomous or t>=2300*(a-1):
                more.add((a+1,b,t+250))
            if t>=4096*(b-1):
                more.add((a,b+1,t+850))
        states = more
    return max(a for a,b,t in states),max(b for a,b,t in states),max(t for a,b,t in states)


def fixture():
    rows = []
    for kind in ('recent','broad'):
        for tx in (74,84):
            floor = (1151 if kind=='recent' else 1172)+tx-84
            pairs = [['0x28454','0xe438',10196,[[1172,2266],[1340,1340],[2333,floor]]],
                     ['0x28454','0xf08c',10196,[[1,1082]]],
                     ['0x28454','0x2b4f8',10196,[[1,1086]]],
                     ['0x28454','0x1234',1,[[2433,1]]],
                     ['0xec26','0xe438',1,[]]]
            if kind=='broad':
                pairs += [['0x28454',q,1,[]] for q in ('0x1168a','0x27812')]
            tag = dict(timerBounds=dict(byPair=pairs))
            rows.append(dict(model=[kind,tx,1],regular=tag,conditionalZ15=tag))
    return dict(models=rows)


class Warm(unittest.TestCase):
    def test_orders(self):
        p = z.pulse()
        self.assertEqual(services(False),(11,2,p['total']))
        self.assertEqual(services(True),(3,2,p['autonomous']))
        self.assertEqual((p['timer'],p['timerAutonomous']),(1706,2540))

    def test_clocks(self):
        for t,high,limit in ((1151,31613,4847),(1172,31592,4826)):
            self.assertEqual(z.bound(t),dict(counter=high,total=limit))
            self.assertEqual(32768-high-4,t)
            self.assertLess(32768-(high+1)-4,t)
            for level in range(16):
                total = limit+3001*level
                self.assertEqual(z.bound(t,level)['total'],total)
                for c in (0,1,2000,29523,high):
                    # Permit the full suffix through RETI before each
                    # sample. The +128 clamp cannot repair this boundary.
                    p = c+84+550+4
                    for excess in (0,1):
                        correction = z.w.retry(total-c+excess,p,level)
                        top = max(p+128,min(32768,correction))
                        self.assertEqual(top-c-4,t-excess)

    def test_pulse(self):
        for c in range(z.COUNTER+1):
            # A late sample still admits the longest interval when the
            # stamp lies within the checked prefix of the current TX.
            stamp = max(0,c-4292)
            top = min(32768,z.w.retry(-stamp,c+638,0))
            self.assertGreaterEqual(top-c-4,1706)
            self.assertGreater(top,c+638+128)
        # A previous pulse alone gives no such guarantee.
        self.assertEqual(z.w.retry(6002,1000,0),1001)

    def test_curves(self):
        rows = z.curves(fixture())
        self.assertEqual(len(rows),8)
        for r in rows:
            self.assertEqual((r['requiredA'],r['autonomousA']),(1340,1172))
            self.assertEqual(len(r['remaining']),2 if r['model'][0]=='broad' else 0)
        for index,value in ((0,2333),(3,2434)):
            bad = fixture()
            last = bad['models'][0]['regular']['timerBounds']['byPair'][index][-1][-1]
            last[0] = value
            if not index:
                last[1] += 1
            self.assertRaises(AssertionError,z.curves,bad)


if __name__=='__main__':
    unittest.main()
