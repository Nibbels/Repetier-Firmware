"""Check the envelope independently using forward execution and exact frame ends."""
import unittest
from parallel.d import credit_x as c


def previous_ends(limit,work):
    # For each possible total count and each k, take the earliest feasible s.
    peak=0
    for n in range(1,(limit+639)//640+1):
        first=min(640,limit-(n-1)*640)
        for k in range(n):
            t=work+901+k*82
            while True:
                due=work+901+k*82+((t-1)//4096)*232
                if due==t:
                    break
                t=due
            if t<first+640*k:
                peak=max(peak,n-k)
    return peak


class Coupling(unittest.TestCase):
    def test_paired_limit(self):
        for g in range(65,71):
            for d,idle in ((0,0),(1,0),(231,11),(372,0),(930,0),(0,1012)):
                end=c.deadline(g,d,idle)
                for r in (0,1,2):
                    need,_,_=c.budget(end,r)
                    self.assertLessEqual(previous_ends(end,need),r)
                    self.assertGreater(previous_ends(end,need-1),r)

    def test_adjacent_phases(self):
        self.assertEqual(c.earliest(0),2146)
        self.assertEqual(c.deadline(67),11252)
        self.assertEqual(c.budget(11252),(7377,18,372))
        self.assertEqual(c.budget(11259)[0],6704+680)
        self.assertEqual(c.budget(11260)[0],6704+681)
        self.assertEqual(c.budget(18*640)[0],7645)
        self.assertEqual(c.budget(0),(0,0,0))

    def test_different_origins(self):
        for g in range(65,71):
            for paid in (0,285,406,570,680):
                for before in (False,True):
                    t=c.threshold(g,6704+paid,before)
                    for x in range(max(t-1,0),t+1):
                        z=c.deadline(g,x,0) if before else c.deadline(g,0,x)
                        self.assertEqual(previous_ends(z,6704+paid)<=2,x==t)

    def test_binding_and_rejection(self):
        self.assertEqual(c.deadline(65,idle=100000),3*640)
        self.assertEqual(c.deadline(67,d=100000),640)
        for g,d,i in ((64,0,0),(67,-1,0),(67,0,-1),(67.0,0,0)):
            with self.assertRaises(ValueError):
                c.deadline(g,d,i)
