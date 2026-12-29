"""Pair signs, active-service chronology and the limiting old pulse."""
from itertools import product
from unittest import TestCase

from joint import wait_limit as w


class Limit(TestCase):
    def test_signs(self):
        for q,h,x,y in product(range(-40,41),range(35),(-1,1),(-1,1)):
            if w.pair(q,h,x,y):
                self.assertEqual(x,y)
                self.assertGreaterEqual(q*x,2)
            if x!=y or abs(q)<2:
                self.assertFalse(w.pair(q,h,x,y))
        self.assertTrue(w.pair(-2,1,-1,-1))
        self.assertFalse(w.pair(-2,2,-1,-1))
        self.assertTrue(w.pair(2,0,1,1))

    def test_balance(self):
        for q,h in product(range(-40,2),range(35)):
            if q+h<0:
                self.assertLessEqual(q+1,0)
            if q+h>0:
                self.assertLessEqual(q-1,0)
        for q,h,d in product(range(-4,-1),range(3),(-1,1)):
            if w.settle.eligible(q+h,d):
                for earlier in range(-4,q):
                    self.assertTrue(w.settle.eligible(earlier+h,1))

    def test_select_before_reti(self):
        result = w.bounds()
        services = 42*64+4234
        step = 38*64+4234
        latest = []
        for debt,h,turn in product(range(2,5),range(3),(0,1)):
            if debt-h<1+turn:
                continue
            end = 1+services*(1+turn)
            for i in range(1,debt):
                if debt-h<i:
                    break
                latest.append(40-1001-47338+19551+end-262)
                end += step
        self.assertEqual(max(latest),result['lastOldPulseBy'])
        self.assertLess(max(latest),-1785)
        self.assertEqual(20511+38*64+3963+9,26915)
        self.assertEqual(40-1001-27787+26915,max(latest))
        self.assertEqual(max(latest)+48,-1785)

    def test_activation_required(self):
        self.assertRaises(ValueError,w.pair,-2,0,0,-1)
        self.assertRaises(ValueError,w.pair,-2,-1,-1,-1)
        r = w.bounds()
        self.assertEqual(r['remainingAtRelease'],[2,3])
        self.assertLess(r['baseLag'],r['afterPenultimate'])
        self.assertFalse(r['afterRelease']['releaseProof'])
