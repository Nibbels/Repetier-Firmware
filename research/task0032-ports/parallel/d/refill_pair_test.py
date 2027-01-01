"""Small independent checks on the strict boundaries and nested costs."""
from itertools import permutations, product
import unittest

from parallel.d import refill_pair as rp

PULSE = (-1,-1,0)


class Tests(unittest.TestCase):
    def test_pilot(self):
        row = rp.pilot()
        self.assertEqual(row['selected'], [634,717])
        self.assertEqual(row['retiByFromRemoval'], 799)
        self.assertEqual(row['fromA']['lastSlack'],466)
        self.assertEqual(row['fromA']['ringBy'],32)
        self.assertEqual(row['fromA']['ageThroughJ'],717)

    def test_backlog(self):
        # Even two already completed bytes (age 717) fit. At 718
        # the second RETI can coincide with the third byte end.
        picks = [397,480]
        self.assertEqual(rp.certificate(717,253,picks)['lastSlack'],1)
        self.assertIsNone(rp.certificate(718,253,picks))
        self.assertIsNone(rp.certificate(717,254,picks))
        self.assertEqual(rp.certificate(718,252,picks+[564])['count'],3)
        self.assertEqual(rp.certificate(849,252,picks+[564])['readAges'][0],1279)
        self.assertIsNone(rp.certificate(850,252,picks+[564]))
        self.assertIsNone(rp.certificate(0,255,[200]))
        self.assertEqual(rp.certificate(0,254,[200])['count'],1)

    def test_followup(self):
        self.assertEqual(rp.service(-2,1,0),(183,2744))
        self.assertEqual(rp.service(-2,1,40),(156,2726))
        # For rest=1, next autonomous A is allowed at 230.
        self.assertEqual(rp.selections((-1,-1,1),74,timer_from=500),[])
        self.assertEqual(rp.selections((-1,-1,1),73,timer_from=500),[229])
        for state in ((-1,1,0),(-2,-1,0),(-1,-1,255),(-1,-1,-1)):
            with self.assertRaises(ValueError):
                rp.service(*state)

    def test_first_timer(self):
        for t,ok in ((958,False),(959,True)):
            picks = rp.selections(PULSE,392,333,timer_from=t)
            self.assertEqual(bool(rp.certificate(252,30,picks)),ok)
        self.assertEqual(picks,[958,1244,1389])
        self.assertEqual(rp.certificate(252,30,picks)['lastSlack'],197)

    def test_service_orders(self):
        # Independently insert Timer1 after every possible partial order.
        # RX j is last, earlier work can include any subset of B and OVF.
        for b,o in product((0,333),(False,True)):
            rival = [v for v in (b,85*o) if v]
            picks = rp.selections(PULSE,6,b,o)
            for i,limit in enumerate(picks):
                worst = 0
                for selected in product((0,1), repeat=len(rival)):
                    work = [v for v,keep in zip(rival,selected) if keep]+[82]*i
                    for order in set(permutations(work)):
                        t = 231+6
                        for j in range(len(order)+1):
                            clocks = t + sum(order[j:]) + (202,203,204,269,270)[len(order)-j]
                            worst = max(worst,clocks)
                            if j < len(order):
                                t += order[j]+2
                        worst = max(worst,t)
                self.assertEqual(worst,limit)

    def test_common_limit(self):
        for b,o in product((0,333),(False,True)):
            first = 231+6+b+85*o+2*(int(b>0)+int(o))
            for t in (0,first+1,first+85,first+169):
                picks = rp.selections(PULSE,6,b,o,t)
                x = 1246-picks[0]
                self.assertLessEqual(picks[1]-picks[0],347)
                self.assertLessEqual(picks[2]-picks[0],431)
                self.assertEqual(rp.certificate(x,252,picks)['count'],3)
                self.assertIsNone(rp.certificate(x+1,252,picks))

    def test_bad_cuts(self):
        for cuts in ((0,-1,[200]),(0,256,[200]),(-1,30,[200]),(0,30,[]),
                     (0,30,[20,24]),(0,30,[200.5])):
            with self.assertRaises(ValueError):
                rp.certificate(*cuts)


if __name__ == '__main__':
    unittest.main()
