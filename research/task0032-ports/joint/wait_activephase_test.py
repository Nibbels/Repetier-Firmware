from itertools import product
from unittest import TestCase

from joint import wait_activephase as phase


class ActivePhase(TestCase):
    def test_calendar(self):
        for delay,tx in product((0,1,123,235),(1,61,74,78,84)):
            offsets = [set() for _ in range(640)]
            for now in range(delay+1):
                for rx in range(now+1,now+1+tx):
                    offsets[rx%640].add(rx-now)
            for k,values in enumerate(offsets):
                bounds = phase.interval(k,delay,tx)
                actual = set(range(bounds[0],bounds[1]+1)) if bounds else set()
                self.assertEqual(actual,values)

    def test_last_openings(self):
        # Try all six previous admissions with a loose bound of three
        # pending bytes. At a free spot everything older must have gone.
        winners = set()
        for seq in product('.AR',repeat=6):
            if seq.count('A')>1:
                continue
            cost = 7+233*seq.count('A')+82*seq.count('R')
            if max(0,seq.count('R')-3)*640+1>cost+84:
                continue
            self.assertIn('.',seq)
            following = ''.join(seq).rsplit('.',1)[-1]
            span = len(following)+2+233*following.count('A')+82*following.count('R')
            if following.count('R')*640+1<=span+84:
                winners.add(following)
        self.assertEqual(winners,{'','A'})
        self.assertEqual(phase.last(),(1,235))

    def test_late_timer(self):
        data = phase.covered()
        self.assertEqual(len(data),36)
        for k,r in data.items():
            tx = int(k.split('/')[1])
            price = phase.wire.prices()[k.split('/')[0]]
            tail = phase.wire.cut.TAILS[k.split('/')[2]]
            possible = set()
            late = set()
            for at,x in product((0,1),range(1,tx+1)):
                possible.add(at+x)
                if x+1280<=tx+tail+price+33:
                    late.add(at+x)
            self.assertEqual(r['open'],len(late))
            self.assertEqual(r['possible'],len(possible))

    def test_controls(self):
        for args in ((640,),(-1,),(0,236),(1.0,),(1,1,85),(1,1,False)):
            self.assertRaises(ValueError,phase.interval,*args)
