"""X44 #2995, shorter old returns with independent timer order checks."""
from itertools import product
from unittest import TestCase

from joint import wait_short as w
from joint.timer_test import COMMON, model


def sample(pc,tx):
    base = model()
    key = pc,0x93aa
    table = {key[1]:(377,378,382,384,386,388,390)}
    return (base[0],tx,1,{key:COMMON},table,{},*base[6:8],
            {pc:base[8][w.g.Z]},base[9],{pc:{0:w.g.OLD[pc]}},{},*base[12:])


class Short(TestCase):
    def test_dms(self):
        for pc,tx in product((w.REST,w.LONG),(74,84)):
            case = sample(pc,tx)
            key = pc,0x93aa
            points = w.replay(case,{},key,w.NO_CLOCK)
            delta = tx-84-6*int(pc==w.LONG)
            expected = ((1,1059+delta),(827+delta,827+delta),(1080+delta,1))
            if (tx,pc)==(74,w.LONG):
                expected = ((1,811),(1064,1))
            self.assertEqual(points,expected)
            self.assertEqual(w.replay(case,{},key,w.SETTLED),((1,1),))
            self.assertEqual(case[10][pc],{0:w.g.OLD[pc]})
            self.assertEqual(case[3][key],COMMON)

    def test_union(self):
        left = [[1,6],[4,4],[5,2]]
        right = ((2,5),(3,4),(5,3),(6,1))
        alt = w.union(left,right)
        self.assertEqual(alt,[[1,6],[2,5],[3,4],[5,2],[6,1]])
        other = [[1,4],[4,2],[7,1]]
        bounds = w.summary({'p':{'q':alt,'r':other}})
        for x,y in product(range(1,9),repeat=2):
            def ok(curve):
                return any(x>=a and y>=t for a,t in curve)
            self.assertEqual(ok(alt),ok(left) or ok(right))
            self.assertEqual(ok(bounds['curve']),ok(alt) and ok(other))
        self.assertEqual(bounds['earliestA'],7)
        self.assertEqual(bounds['maxAge'],2314)
        self.assertEqual(bounds['critical'],[['p','r']])
        direct = w.summary({'p':{'q':[[1,1]]}})
        self.assertEqual((direct['ticks'],direct['maxAge']),(0,None))
        self.assertRaises(AssertionError,w.union,[[0,1]])
        self.assertRaises(AssertionError,w.union,[[1,w.g.f.LIMIT+1]])

    def test_scope(self):
        for p,q in product(w.SITES,(*w.EXTERNAL,0x1168a,0x27812)):
            self.assertFalse(w.eligible((p,q)))
        self.assertFalse(w.eligible((w.g.Z,0x93aa)))
        self.assertTrue(w.eligible((w.REST,0x93aa)))
        case = sample(w.REST,84)
        self.assertRaises(AssertionError,w.replay,case,{},(w.REST,w.g.CLI),w.NO_CLOCK)
        self.assertRaises(AssertionError,w.replay,case,{},(w.REST,0x93aa),w.OTHER)
        case[10][w.REST][0] -= 1
        self.assertRaises(AssertionError,w.replay,case,{},(w.REST,0x93aa),w.NO_CLOCK)

    def test_prices(self):
        for pc,short,equal in ((w.REST,365,230),(w.LONG,359,224),(w.WARM,420,285)):
            self.assertEqual(w.g.price(pc,w.NO_CLOCK),short)
            self.assertEqual(w.g.price(pc,w.SETTLED),equal)
        self.assertEqual(w.g.price(w.WARM,w.OTHER),281)
