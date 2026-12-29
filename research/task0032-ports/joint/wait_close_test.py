"""Independent forward counting of serial arrivals and the terminal window."""
from itertools import product
from unittest import TestCase

from joint import wait_close as w


def timeline(budget,price,at):
    # Relax all priorities after D. Let up to three bytes be ready.
    # After an initially full shifter, the next completion requires
    # a new start. Credit the first TX shift at the instant D ends.
    # Empty TX can only end a word and has the same upper price.
    states = {(budget,0,0)}
    for t in w.ret.PLACES[at+1:]:
        new = set(states)
        for b,r,x in states:
            now = t-w.ret.PLACES[at]+183+423*(budget-b)+82*r+price*x
            if b:
                new.add((b-1,r,x))
            if r<3 or now>=608+(r-3)*640:
                new.add((b,r+1,x))
            if x<2 or now>=183+640*(x-1):
                new.add((b,r,x+1))
        states = new
    return states


class Close(TestCase):
    def test_orders(self):
        for b,price in product((0,1),(74,84)):
            info = w.uart(b,price)
            last = 0
            for site in range(len(w.ret.PLACES)):
                for left,r,x in timeline(b,price,site):
                    self.assertLessEqual(r,info['rx'])
                    self.assertLessEqual(x,info['tx'])
                    value = 183+207-w.ret.PLACES[site]+163+(b-left)*423+r*82+x*price
                    last = max(last,value)
            self.assertLessEqual(last,info['matchBy'])
            self.assertEqual(last,info['matchBy'])

    def test_timer_counts(self):
        for tx in (74,84):
            data = w.coarse(tx)
            high = 0
            for b,o in product(range(3),repeat=2):
                for r in range(17-b-o):
                    x = 16-b-o-r
                    high = max(high,183+207+163+b*423+o*111+r*82+x*tx)
            self.assertEqual(high,data['matchBy'])
            self.assertLess(high,2744)
            self.assertLess(high,4096)

    def test_coincident_pwm(self):
        # A B that becomes ready just as another peer is admitted
        # can lose this boundary, then only the winning D intervenes.
        for own,peer in product(w.ret.PLACES,(0,82,84,111,423)):
            for gap in (0,209):
                self.assertLess(peer+own+gap,w.carry()['pwm'])
        for match in (-5962,-2961):
            oldest = match-w.coarse()['matchBy']-w.carry()['overflow']
            self.assertGreater(oldest,-13632)
        self.assertGreater(4096,2*423+4)

    def test_boundaries(self):
        r = w.bounds()
        for k,need in ((15,2841),(16,1746)):
            self.assertEqual(r['cuts'][k]['withBAtLeast'],need)
            self.assertGreater(need,1556)
            self.assertEqual(w.bound(k,74)['latest'],1029)
            self.assertEqual(w.bound(k,84)['latest'],1049)
        self.assertEqual(1049+37,1086)
        self.assertEqual(1049+478,1527)
        self.assertGreater(1556,1086)  # losing the flag history matters
        self.assertEqual(w.uart(1)['latest'],1222)
        self.assertLess(w.uart(1)['latest'],w.uart(1)['nextTx'])

    def test_guards(self):
        for k in (14,17):
            self.assertRaises(ValueError,w.bound,k)
        for b in (-1,2,True):
            self.assertRaises(ValueError,w.uart,b)
        self.assertRaises(ValueError,w.uart,0,90)
        self.assertRaises(ValueError,w.coarse,0)
        self.assertRaises(AssertionError,w.combine,{}, {})
