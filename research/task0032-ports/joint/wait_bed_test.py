from itertools import product
from unittest import TestCase

from joint import wait_bed as b


class Bed(TestCase):
    def test_mask_and_falling_edge(self):
        for v in (0,-1,256,False,91.0):
            self.assertRaises(ValueError,b.latch,v)
        self.assertEqual([x for x in range(1,256) if b.latch(x)==12],[12,13])
        self.assertEqual(b.latch(91),90)

    def test_boundary_for_all_relaxation_counters(self):
        for r in range(71):
            for d in (321,322):
                rows = [b.forecast(d,r,x,t,f,o) for x,t,f,o in
                        product(range(1,11),(False,True),(False,True),(False,True))]
                self.assertEqual(sum(v['loss'] for v in rows),40 if d==322 else 0)
                self.assertEqual(min(v['margin'] for v in rows),-19 if d==322 else 6+bool(r))
                self.assertEqual(max(v['read'] for v in rows),2126 if d==322 else 2101-bool(r))

    def test_edge(self):
        for d,r,x,t,f,o in product((321,322),(0,70),range(1,11),*(3*[(False,True)])):
            early = b.forecast(d,r,x,t,f,o,12)
            self.assertEqual(early,b.forecast(d,r,x,t,f,o,13))
            self.assertFalse(early['loss'])
            self.assertLessEqual(early['read'],1746)

    def test_grid(self):
        phases = list(product(range(1,11),*(3*[(False,True)])))
        allrows = [(args,s) for args in phases for s in b.cases(args)]
        self.assertEqual(len(set(allrows)),len(allrows))
        self.assertEqual(sum(b.grid.leaves(s[3]) for _,s in allrows),3866)
        for d in (321,322):
            self.assertEqual({s[0] for _,s in allrows if s[1]==d},set(range(1,256)))
            self.assertEqual({s[3] for _,s in allrows if s[1]==d},set(range(184,201)))
