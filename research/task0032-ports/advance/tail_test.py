"""Independent boundary, path and counterexample checks for the last X slots."""
from itertools import product
from math import isqrt
from unittest import TestCase

from advance import tail as x


def last_direction(q,h,d):
    """Stop at any COMPA boundary, including the direction write."""
    while True:
        yield q,d
        p = q+h
        if not p:
            return
        direction = 1 if p>0 else -1
        if direction!=d:
            if abs(p)<2:
                return
            d = direction
        else:
            q -= direction


class Tail(TestCase):
    def test_deadlines(self):
        rows = x.bounds()
        for name,threshold,earliest,latest,terms in (
                ('short',892,24681,25193,(68620,38964,27786)),
                ('mixed',874,24681,25193,(68620,38964,27786)),
                ('long',1366,18015,18271,(62334,35477,35477))):
            row = rows[name]
            self.assertEqual(row['minimum'],threshold)
            self.assertEqual(row['times'],terms)
            self.assertEqual(row['periods'][36]['lastStep'],earliest)
            self.assertEqual(row['periods'][40]['lastStep'],latest)
            for i,period in row['periods'].items():
                by = [19585+k*(6666+(i-36)*64) for k in range(7)]
                self.assertEqual(period['margin'],[a-by[k] for a,k in zip(terms,(6,2,0))])

    def test_energy(self):
        for case in x.CASES.values():
            start,cut,g,_ = case
            speed = min(v for v in range(2000) if v*g>=2**17)
            length = start-1+next(n for n in range(10) if n*x.G>=speed**2)
            self.assertRaises(ValueError,x.corridor,length,speed-1,case)
            self.assertRaises(ValueError,x.corridor,length-1,speed,case)
            floor = x.corridor(length,speed,case)
            # Vary target independently at every step. From either
            # entry extreme, enforce braking even on a regulator drop.
            for entry in (0,x.G*length):
                energies = {entry}
                for d in reversed(range(cut+1,length)):
                    next_values = set()
                    for value,target in product(energies,(speed,speed+1,14939)):
                        new = max(value-x.G,min(value+x.G,target**2,d*x.G))
                        self.assertLessEqual(new,d*x.G)
                        if d<start:
                            self.assertGreaterEqual(isqrt(new),floor[d-cut-1])
                        next_values.add(new)
                    energies = next_values

    def test_old_hold(self):
        # A newly executable positive singleton needs a strict rise
        # of h from two. It must precede the low publication.
        for case in x.CASES.values():
            start,cut,_,hi = case
            last = x.windows(case,6922)['last']
            for d in range(cut+1,start):
                target = x.lead(-1,2,hi,x.root(d))
                self.assertEqual(target>2,d>=last)
        # Exact equality at either controlling service deadline fails.
        for case in x.CASES.values():
            room = min(x.windows(case,6922)['margin'][1:])
            x.windows(case,6922,x.t.PUBLICATION+room-1)
            self.assertRaises(ValueError,x.windows,case,6922,x.t.PUBLICATION+room)

    def test_positive_epochs(self):
        # Search all service prefixes still above -2. Once at -2 the
        # lead floor prevents a return. Allow arbitrary switches among
        # the nominal high targets independently at every publication.
        for start,cut,_,hi in x.CASES.values():
            states = {(q,d,start if q>=2 else None,0)
                      for q,d in product(range(-1,6),(-1,1))}
            for k in reversed(range(cut+1,start)):
                following = set()
                for q,d,since,sent in states:
                    for h in range(2,1+x.root(k)*hi//65536):
                        if q+h==1 and d==-1:
                            following.add((q,d,None,0))
                            continue
                        for after,direction in last_direction(q,h,d):
                            if after>=-1:
                                following.add((after,direction,since or k,sent+q-after))
                states = following
            possible = set()
            for q,d,since,sent in states:
                if since:
                    available = x.duration(since,cut)-(19551 if since<start else 0)
                    if 19585+sent*6922<available:
                        continue
                possible.add((q,d))
            self.assertEqual(possible,{(-1,-1)})

    def test_closed_suffix(self):
        for case in x.CASES.values():
            _,cut,lo,hi = case
            for gain in range(lo,hi+1):
                # Include held positive debt before the cut and all
                # possibilities for STEP and DIR after each publication.
                states = {(q,h,d) for q,h,d in product(range(-34,0),range(2,6),(-1,1))
                          if q<=-2 or d==-1}
                for k in reversed(range(cut+1)):
                    targets = {divmod(gain*v,65536)[0] for v in range(x.root(k)+1)}
                    # Allow both roundings at every nonzero rate.
                    after = set()
                    for q,h,d in states:
                        for floor in targets:
                            for extra in range(1+int(k>0 and q+h<=0 and h>floor)):
                                new = floor+extra
                                for debt,direction in last_direction(q,new,d):
                                    self.assertTrue(x.safe(debt,direction))
                                    after.add((debt,new,direction))
                    states = after
                self.assertFalse(any(q==-1 and d==1 for q,h,d in states))

    def test_seen_gaps(self):
        self.assertEqual(x.infer([20247,15664,13303,11797]),[905,1087,1235,1361])
        self.assertRaises(ValueError,x.infer,[21000,15664,13303,11797])
        self.assertRaises(ValueError,x.infer,[19000,15664,13303,11797])
        self.assertRaises(ValueError,x.infer,[20247,15664,13303])
