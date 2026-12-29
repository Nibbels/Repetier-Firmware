from itertools import product
from unittest import TestCase

from joint import wait_oldpwm as p


PATHS = dict(idle=[674,675,684,686],split=[670,671,672,1179])
TRACE = dict(productive=[322,324,326,340],foreground=[381,383,385,387,389],
             withB=-293,withoutB=132)


class OldPWM(TestCase):
    def test_all_subpaths(self):
        edges = [[(1,2),(2,5)],[(2,3),(3,2)],[(3,4)],[(4,2)],[]]
        def routes(i):
            if not edges[i]:
                yield [(i,5)]
            for j,cost in edges[i]:
                for tail in routes(j):
                    yield [(i,cost),*tail]
        for pattern in product((False,True),repeat=3):
            opened = (False,*pattern,False)
            actual = p.fragments(list(zip(opened,edges)),3)
            for k,value in enumerate(actual):
                # Exhaust every subpath, with a vector entry only at the root.
                expected = 0
                for path in routes(0):
                    for i,(start,_) in enumerate(path):
                        for end in range(i+1,len(path)+1):
                            section = path[i:end]
                            if sum(opened[u] for u,t in section)<=k:
                                total = sum(t for u,t in section)+8*(start==0)
                                expected = max(expected,total)
                self.assertEqual(value,expected)

    def test_invalid_graph(self):
        self.assertRaises(ValueError,p.fragments,[],1)
        self.assertRaises(ValueError,p.fragments,[(False,[])],-1)
        self.assertRaises(AssertionError,p.fragments,[(True,[])],1)
        self.assertRaises(AssertionError,p.fragments,[(False,[(0,1)])],1)

    def test_first_deadline(self):
        row = p.bounds(PATHS,TRACE)
        self.assertEqual(row['selectionLimit'],2490-423)
        self.assertEqual(row['latest'],-15306)
        self.assertEqual([row['paths'][k]['elapsed'] for k in ('idle','split','productive')],
                         [2358,2346,2247])
        self.assertEqual(row['lfMargin'],132)
        self.assertEqual(p.w.prices(5),[423,423,354,354,423])
        # Include a full A already running across the flag.
        self.assertGreater(p.w.A_GAP-p.w.A,row['selectionLimit'])

    def test_counting_an_extra_open_instruction_would_matter(self):
        # Split can exceed the deadline if a rearm were possible on that path.
        self.assertGreater(423+6+2*231+PATHS['split'][3]+389+204+423,2490)
        broken = PATHS|dict(split=[670,671,1179])
        self.assertRaises(AssertionError,p.bounds,broken,TRACE)

    def test_cr_and_lf_cut_are_distinct(self):
        age = p.w.bounds()
        self.assertEqual(p.FLAG,age['bFlags'][0])
        self.assertEqual(age['cut']-p.FLAG,2468)
        self.assertEqual(p.s.LEFT-p.FLAG,2490)
        self.assertEqual(p.s.CUT-p.FLAG,14464)
        self.assertEqual(p.s.CUT-p.s.LEFT,11974)

    def test_drop_prefix_before_lf15(self):
        self.assertEqual(p.late_bound(11912,4056,2490),112712)
        self.assertEqual(p.late_bound(3000,2491,2490),510)
        self.assertEqual(p.late_bound(2000,1999,2490),0)
        self.assertRaises(ValueError,p.late_bound,1,-1,0)
        # Deleting an initial prefix can remove at most its number of points.
        points = list(range(1,38,2))
        for end,k in product(range(38),range(5)):
            before = p.s.ack.missed(points,k,span=4)[k]
            after = p.s.ack.missed([t for t in points if t>end],k,span=4)[k]
            self.assertLessEqual(p.late_bound(38,before,end),38-end+66*after)
