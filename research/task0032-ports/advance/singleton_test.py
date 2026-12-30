"""X44 singleton recovery and negative controls for carry and ownership."""
from fractions import Fraction
from itertools import product
from math import floor
from unittest import TestCase
from unittest.mock import patch

from advance import singleton as s


class Singleton(TestCase):
    def test_matrix(self):
        matrix,total,other = s.bounds()
        self.assertEqual((total,other),(1603,134))
        self.assertEqual(max(matrix['mixed']),1463)
        self.assertEqual(matrix['long'],[1572,139,139])
        with patch.object(s.b,'EMPTY',650):
            self.assertRaises(AssertionError,s.bounds)

    def test_rounded_windows(self):
        # Independent binary32 carries and direct slot positions for
        # low, full and changing flow, including all profile handoffs.
        jobs = s.b.bounds()[0]
        matrix = s.bounds()[0]
        f = s.b.profiles.f
        for first,second,rest,mode in product(jobs,jobs,(-.5,0.,.49),(0,1,2)):
            x = 0
            positions = []
            for side,(_,_,targets,rows) in enumerate((first,second)):
                prev = 0.
                for j,((_,e),(n,_,_)) in enumerate(zip(targets,rows,strict=True)):
                    scale = f(f(.33)*f(.30)) if mode==0 or mode==2 and j%5 else 3.
                    w = f(f(f(e-prev)*scale)*280)
                    count = floor(w+.5)
                    rest = f(f(w-count)+rest)
                    step = (rest>=.5)-(rest<-.5)
                    rest = f(rest-step)
                    count += step
                    positions.extend(x+k*n//count for k in range(count))
                    x += n
                    prev = e
                if not side:
                    cut = x
            worst = max(v-u for u,v in zip(positions,positions[1:]) if u<cut)
            self.assertLessEqual(worst,matrix[first[0]][jobs.index(second)])

    def test_exact_carry_edge(self):
        half = Fraction(1,2)
        line = [(7,Fraction(1))]
        self.assertEqual(s.distance(line,[(8,half),(8,half)]),15)
        self.assertEqual(s.distance(line,[(8,half),(8,half-Fraction(1,1<<24)),*line]),23)
        self.assertRaises(ValueError,s.distance,line,[(8,half)])
        self.assertRaises(ValueError,s.distance,[],line)
        # Repeatedly erasing carry could produce arbitrarily many empty
        # 0.3-step lines. Such resets are outside the bound.
        self.assertEqual([floor(.3+.5) for _ in range(12)],[0]*12)

    def test_signed_balance(self):
        for lead,direction,extra in product(range(112),(-1,0,1),(0,1)):
            required = 1+1+extra
            pending = required+lead
            self.assertTrue(s.a.ss.eligible(pending,direction))
            self.assertGreaterEqual(pending-lead,2)
        self.assertFalse(s.a.ss.eligible(1,-1))
        self.assertTrue(s.a.ss.eligible(1,-1,True))
        self.assertFalse(s.a.ss.eligible(-1,1))
        self.assertFalse(s.a.ss.eligible(-1+1,1))
