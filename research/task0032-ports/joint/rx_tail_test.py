"""X44 suffix certificate tests without archives."""
from functools import cache
from random import Random
import unittest

from joint import rx_tail as tail

f = tail.f


def cost(i,d,t):
    return (0xec26 if d==170 else 0xe7f6,(1,)*i+(t+d,)*(7-i),(i,t))


def direct(base,i,n,tx,zone):
    """Enumerate all service orders using only upper charges.

    No formula for the last possible fourth slot. Ignore early gaps,
    visibility of B, and eligibility of A1. Allow A2 at TX+2470.
    """
    row = ((base,)*i+tuple(base+x for x in (tail.POSITIVE if n==5 else tail.SHORT)))
    b = (737,848,806,806)[zone]
    @cache
    def visit(a,pwm,overflow,r):
        if r==n:
            return 0,0
        k = a+pwm+overflow+r
        tick = tx+row[k]+231*a+b*pwm+85*overflow+82*r
        calls = [visit(a,pwm,overflow,r+1)]
        if a==0 or (a==1 and tick>=tx+2470):
            calls.append(visit(a+1,pwm,overflow,r))
        if not pwm:
            calls.append(visit(a,1,overflow,r))
        if not overflow and not zone:
            calls.append(visit(a,pwm,1,r))
        calls.append((tick+33 if r==3 else 0,tick+82))
        return tuple(map(max,zip(*calls)))
    return visit(0,0,0,0)


class Tail(unittest.TestCase):
    def test_orders(self):
        random = Random(2995)
        for _ in range(150):
            i = random.randrange(2,7)
            times = tuple(sorted(random.sample(range(1,1510),7)))
            when = i,times[i]-170
            args = (times,when,random.choice([737,848,806]),random.choice([74,84]),
                    random.choice([1,1450,2531]),f.chain.COMMON,random.randrange(8),231,85)
            a,b = tail.first_three(*args),tail.orders(*args)
            self.assertTrue(f.dominates(a,b) and f.dominates(b,a))
            self.assertTrue(f.dominates(f.failures(*args),a))

    def test_maximum_bases(self):
        # The certificate and all event times are monotone in base.
        # Check each of the 80 maxima and its first rejected successor.
        seen = 0
        for tx in (74,84):
            for d in (170,202):
                for i in range(2,7):
                    for z in range(4):
                        lo,hi = 1,4096
                        def result(t):
                            return tail.window(*cost(i,d,t),tx,z)
                        while hi-lo>1:
                            m = (lo+hi)//2
                            if result(m):
                                lo = m
                            else:
                                hi = m
                        n,read,end = result(lo)
                        self.assertIsNone(result(hi))
                        self.assertEqual(n,5 if d==202 else 6)
                        r,e = direct(lo,i,n,tx,z)
                        self.assertTrue(r<=read<3200 and e<=end<n*640)
                        seen += 1
        self.assertEqual(seen,80)

    def test_border(self):
        tail.geometry()
        self.assertIsNotNone(tail.window(*cost(2,170,930),84,0))
        self.assertIsNone(tail.window(*cost(2,170,931),84,0))
        self.assertIsNone(tail.window(*cost(1,170,500),84,0))
        self.assertIsNone(tail.window(0xe7f6,*cost(2,170,500)[1:],84,0))
        self.assertIsNone(tail.window(*cost(2,182,500),84,0))

    def test_third_strict(self):
        def probe(tick):
            args = ((560,1200,tick-248,2400,2450,2500,2550),(7,0),
                    737,84,2531,f.chain.QUIET,0,231,85)
            return tail.first_three(*args)
        self.assertFalse(probe(2526))
        self.assertTrue(probe(2527))


if __name__=='__main__':
    unittest.main()
