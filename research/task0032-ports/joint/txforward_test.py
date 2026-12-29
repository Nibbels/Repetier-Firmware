"""X44 #2995, fixed points, inclusive deadlines and independent slot counts."""
from itertools import permutations, product
import unittest

from joint import later_again_test as examples
from joint import txforward as s


def clock(low,tail):
    return dict(low=low,tail=tail+[tail[-1]]*(138-len(tail)))


WAIT = clock([93,92,91,90,89,35,34,2,1],[0,1,2,3,4,625,626,689,691,692,693])
STEP = clock([143,2,1,0],[0,256,257,258,259,260,881,882,945,947,948,949])
THIRD = clock([2,1,0],[0,1,2])


class FirstTX(unittest.TestCase):
    def test_from_previous_selection(self):
        for price in (74,84):
            result = s.site(s.pwm.WAIT,WAIT,price)
            full = result['whole']
            self.assertEqual(full['iterations'][0],[58785+681,137,693])
            self.assertEqual(full['iterations'][-1],[2894,8,691])
            self.assertEqual((full['slots'],full['rx']),(8,4))
            self.assertEqual(result['vacancy'],dict(slots=7,rx=3,own=689,maxElapsed=2129))
            self.assertEqual([result[k] for k in ('orderedA','nextB','cleanA')],[1299,1968,1724])
            self.assertEqual((result['offerBy'],result['offerByWithoutA']),(2,35))

    def test_byte_ends_at_last_clock(self):
        # A first older RX can be present at +1. A second byte can
        # then finish at +641, exactly at the end of the target TX.
        for price in (74,84):
            own = 641-price-111-82
            for extra,expected in ((-1,0),(0,1)):
                with self.subTest(price=price,extra=extra):
                    value = s.suffix(clock([],[0,1,own+extra]),price,1,0,0)
                    self.assertEqual(value['rx'],expected)

    def test_shallow_sites(self):
        for pc,data,normal,ordered in ((s.ready.THIRD,THIRD,1469,1636),
                                       (s.ready.STEP,STEP,1181,1377)):
            x = s.site(pc,data,84)
            self.assertNotIn('vacancy',x)
            self.assertEqual(x['earliestA'],normal)
            self.assertEqual(x['orderedA'],ordered)
            self.assertEqual(x['offerBy'],0)
        self.assertIsNone(s.qualify(('recent',84,2),None,None,None,None))

    def test_absolute_suffix_counts(self):
        # Enumerate senior orders independently of the fixed point.
        # Even the longest k+1 slot suffix and every allowed ordering
        # must respect the local RX count, post-A age and B deadline.
        count = set()
        for price,a,b,o,r,h in product((74,84),range(2),range(2),range(2),range(5),(0,111)):
            if o>b:
                continue
            result = s.site(s.pwm.WAIT,WAIT,price)
            cost = dict(A=233,B=739 if o else 850,O=87,R=82)
            for jobs in set(permutations('A'*a+'B'*b+'O'*o+'R'*r)):
                top = WAIT['tail'][len(jobs)+1]+h+sum(cost[p] for p in jobs)
                if top+price<1+640*r:
                    continue
                count.add(r)
                self.assertLessEqual(top,result['vacancy']['maxElapsed'])
                self.assertLessEqual(r,result['vacancy']['rx'])
                if b:
                    self.assertGreaterEqual(4097-top,result['nextB'])
                if a:
                    after = jobs[jobs.index('A')+1:]
                    if 'B' not in after:
                        age = WAIT['tail'][len(after)+1]+sum(cost[p] for p in after)
                        self.assertGreaterEqual(2321-age,result['orderedA'])
        self.assertEqual(count,{0,1,2,3})

    def test_two_phase_regions(self):
        case = examples.example()
        x = s.site(s.pwm.WAIT,WAIT,84)
        def run(**change):
            return s.phase_check(case,{},s.pwm.WAIT,x|change,431)
        z = run()
        self.assertEqual(z,dict(requiredA=[1238,1373],withB=8516,phases=10196,covered=True))
        self.assertTrue(run(orderedA=1238,cleanA=1373)['covered'])
        self.assertFalse(run(orderedA=1237)['covered'])
        self.assertFalse(run(cleanA=1372)['covered'])
        self.assertFalse(run(nextB=1532)['covered'])
        self.assertEqual(case,examples.example())


if __name__=='__main__':
    unittest.main()
