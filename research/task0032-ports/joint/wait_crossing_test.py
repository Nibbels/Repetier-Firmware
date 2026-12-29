"""Independent fifth-start and relaxation-counter controls."""
from itertools import product
from unittest import TestCase

from joint import wait_crossing as c


class Crossing(TestCase):
    def test_domain(self):
        for steps,counter in [(320,0),(323,0),(321,-1),(322,71),(321,False)]:
            with self.assertRaises(ValueError):
                c.cut(steps,counter)
        with self.assertRaises(ValueError):
            c.forecast(321,0,0,False,False,False)

    def test_relaxation(self):
        for q in range(71):
            self.assertEqual(c.cut(322,q),(0,q))
            self.assertEqual(c.cut(321,q),(26,q-1) if q else (25,0))

    def test_loss(self):
        for n,r,turn,defer,order in product((321,322),(0,1,70),c.FLAGS,c.FLAGS,c.FLAGS):
            loss = []
            for x in range(1,11):
                row = c.forecast(n,r,x,turn,defer,order)
                if row['loss']:
                    loss.append(x)
                fourth = 2074+x
                self.assertEqual(row['start'],fourth+32)
                if n==321 and not turn:
                    self.assertLess(fourth,row['read'])
                    self.assertLess(row['read'],fourth+32)
            want = [] if n==321 or turn else list(range(1,5+2*defer+order))
            self.assertEqual(loss,want)

    def test_boundary(self):
        d = c.bounds()
        self.assertEqual(d['321/0']['minimum'],19)
        self.assertEqual(d['322/1']['minimum'],-6)
        for defer in c.FLAGS:
            x = 5+2*defer
            for order in c.FLAGS:
                r = c.forecast(322,70,x,False,defer,order)
                self.assertEqual(r['margin'],0)
                self.assertEqual(r['loss'],order)
