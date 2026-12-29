"""X44 #2995, independent checks of earlier services and the long Z branch."""
from itertools import product
import unittest

from joint import wait_prefix as w


class Prefix(unittest.TestCase):
    def test_warm(self):
        for pc,pulse in product(w.TARGETS,(True,False)):
            data = w.limits(pc,pulse)
            n = 9+int(pc==0xec26)
            own = sum((1,1,9,56,1,621 if pulse else 504,n-6))
            self.assertEqual((data['own'],data['openings']),(own,n))
            bound = data['warm']
            # Place the four special services independently. n means
            # absent. Even slots that must be idle may cost 84 here.
            top = age = 0
            for positions in product(range(n+1),repeat=4):
                busy = [p for p in positions if p<n]
                if len(busy)!=len(set(busy)):
                    continue
                costs = dict(zip(positions,(231,837,85,111)))
                jobs = [costs.get(p,84) for p in range(n)]
                top = max(top,own+sum(jobs))
                if positions[0]!=n:
                    age = max(age,own+sum(jobs[positions[0]+1:]))
            self.assertEqual((top,age),(bound['fromFirst'],bound['afterA']))
            self.assertLess(top+1523,4096)
            self.assertEqual(bound['nextA']+age,2321)
            self.assertGreaterEqual(bound['nextA'],86)

    def test_grid(self):
        for span,count in ((2376,688),(2259,1156),(2461,348),(2344,816)):
            mask = w.clear_phases(span)
            self.assertEqual(mask.bit_count(),count)
            # Clock zero is an overflow. The B edges are at 64 modulo
            # 4096. Reconstruct the preceding and the next event.
            for t in range(16384):
                since = min(t,(t-64)%4096)
                until = min(16384-t,4096-(t-64)%4096)
                self.assertEqual(bool(mask & (1<<(16383-t))),until>=1532 and since>span)

    def test_byte_edges(self):
        def possible(own,rx):
            return {(a,h,r,n) for a,h,r,n,_ in w.counts(own,10,rx,0)}
        # The third shifter transfer is no earlier than 42+2*640.
        self.assertIn((1,0,2,3),possible(687,201))
        self.assertNotIn((1,0,2,3),possible(686,201))
        # One older RX permits the target byte at the very last tick.
        self.assertIn((1,0,3,3),possible(693,426))
        self.assertNotIn((1,0,3,3),possible(693,425))

    def test_late_a(self):
        for pc,pulse in product(w.TARGETS,(True,False)):
            row = w.limits(pc,pulse)
            k = 3+int(pc==0xec26)
            for name,h,r in (('noBO',1,2),('noBOT3',0,2),('backlog',0,3)):
                # Price all post-CLI orders. Even the longest order
                # cannot include two earlier TX followed by the target.
                best = 0
                for jobs in product((0,82,84,111),repeat=k):
                    if jobs.count(111)>h or jobs.count(82)>r:
                        continue
                    if jobs.count(84)>1:
                        self.assertLess(k+sum(jobs),682)
                        continue
                    best = max(best,k+sum(jobs))
                self.assertEqual(best+(621 if pulse else 504),row[name]['afterAFromEC14'])

    def test_joint_limits(self):
        for pc in w.TARGETS:
            hit = w.limits(pc,True)
            miss = w.limits(pc,False)
            self.assertLessEqual(201+hit['noBOT3']['fromFirst'],1529)
            self.assertLessEqual(175+hit['backlog']['fromFirst'],1585)
            self.assertGreaterEqual(hit['noBOT3']['nextAFromEC14'],1448)
            self.assertLessEqual(201+miss['noBO']['fromFirst'],1523)
            self.assertGreaterEqual(miss['noBO']['nextAFromEC14'],1454)
            self.assertGreaterEqual(miss['noBOT3']['nextA'],1419)
            self.assertLess(hit['noBOT3']['nextA'],1387)


if __name__=='__main__':
    unittest.main()
