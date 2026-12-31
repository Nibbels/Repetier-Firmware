"""Stationary X release. Independent transition and boundary checks."""
from itertools import product
from unittest import TestCase

from advance import release as r


def old_states(lead):
    # All negative q with p=q+h<0 require an earlier STEP. A counter
    # already off is valid only for a held singleton. If running, at
    # least one old service fits before release. Include every later cut.
    for p,d in product(range(-7,0),(-1,1)):
        if p==-1 and d==1:
            yield p-lead,d,False
        for _ in range(-p+1):
            if d==1:
                if p==-1:
                    yield p-lead,d,False
                    break
                d = -1
            else:
                p += 1
            if p==0:
                break
            yield p-lead,d,True


class Release(TestCase):
    def test_old_clock(self):
        for h in range(7):
            cases = set(old_states(h))
            self.assertEqual({q for q,d,_ in cases if d==1},{-h-1})
            self.assertFalse(any(armed and d==1 for _,d,armed in cases))
            self.assertIn((-h-1,-1,True),cases)

    def test_prices(self):
        # A fresh comparison uses at most two ticks to equality,
        # followed by one flag tick. A previous deadline may cost 42.
        prices_by_interval = r.bounds()
        for i,prices in prices_by_interval.items():
            for name,m in (('long',4),('short',6),('mixed',7)):
                options = []
                for n,d,old in product(range(1,m+1),(-1,1),(False,True)):
                    if n==1 and d==1:
                        continue
                    if n==m and d==1 and old:
                        continue
                    ticks = [42 if old else 3]+[42]*(d==1)+[i+2]*(n-1)
                    options.append(1+sum(t*64+4234 for t in ticks))
                self.assertEqual(prices[name]['eligible'],max(options))
        mixed = prices_by_interval[40]['mixed']
        self.assertEqual(mixed,dict(eligible=52881,drainBy=34351,drainByAfterStep=41209))

    def test_last_singleton(self):
        for limit,step in product((31347,52881),(True,False)):
            allowance = 11672 if step else 18530
            latest = limit-allowance
            for delay in (0,6922,6923,6924,latest-1,latest,latest+1,100000):
                cost = 14168 if step and delay<=6923 else allowance
                self.assertEqual(r.finish(limit,delay,step),max(limit,delay+cost))
            self.assertEqual(r.finish(limit,latest+1,step),limit+1)
        for step,cut,cli in ((False,r.SETTLED,34260),(True,r.SETTLED,41118),
                             (False,r.ANY_Z,34201),(True,r.ANY_Z,41059)):
            self.assertEqual(r.finish(52881,cli+cut,step),52881)
            self.assertEqual(r.finish(52881,cli+cut+1,step),52882)

    def test_premises(self):
        self.assertRaises(ValueError,r.deadline,7,7,6922,27787)
        self.assertRaises(ValueError,r.deadline,7,6,6922,6923)
        self.assertRaises(ValueError,r.deadline,7,6,4426,27787)
        self.assertRaises(ValueError,r.finish,52881,-1,True)
        self.assertRaises(ValueError,r.finish,21090,0,True)
        # Permitting an old active target for the largest reversal
        # would exceed the new deadline by exactly 39 timer ticks.
        self.assertEqual(13845+6*6922-r.deadline(7,6,6922,27787),39*64)
