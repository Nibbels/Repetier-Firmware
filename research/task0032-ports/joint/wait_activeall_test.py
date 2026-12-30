from itertools import permutations, product
from unittest import TestCase

from joint import wait_activeall as m


def brute(points,tx):
    """Enumerate all service orders once. Failure excludes a lower rectangle."""
    rectangles = []
    for order in set(permutations('ATRRR')):
        at,tt = m.LIMIT,m.LIMIT
        remaining = [tx+501+k for k in points]
        done = 0
        for action in order:
            t = remaining.pop(0)
            if t>=m.LIMIT or t+33>=(done+2)*640:
                rectangles.append((at,tt))
                break
            if action=='T':
                tt = t
                remaining = [t+v for v in (204,205,206,409)]
            elif action=='A':
                at = t
                remaining = [v+231 for v in remaining]
            else:
                done += 1
                if t+82<done*640:
                    break
                remaining = [v+82 for v in remaining]
    # Walk every possible A threshold. The lowest T not in any
    # failed rectangle follows directly from its largest upper edge.
    result = []
    for x in range(tx+3,m.LIMIT+1):
        first = 1+max((t for a,t in rectangles if a>=x),default=0)
        if first<=m.LIMIT and (not result or first<result[-1][1]):
            result.append((x,first))
    return result


class ActiveAll(TestCase):
    def test_exact_grid_search(self):
        n = 5
        for edges in product(range(1,n+2),repeat=n):
            if edges[-1]>n or any(x<y for x,y in zip(edges,edges[1:])):
                continue
            truth = lambda i,j: j>=edges[i-1]
            expected = [(i,v) for i,v in enumerate(edges,1)
                        if v<=n and (i==1 or v!=edges[i-2])]
            self.assertEqual(m.frontier(truth,1,n),expected)
        with self.assertRaises(ValueError):
            m.frontier(lambda x,y:False,1,2)

    def test_independent_service_orders(self):
        for tx in (74,84):
            for row in ((516,518,520,522),(1,517,519,521),(377,378,382,384),
                        (1,713,715,717),(1,796,797,798),(795,796,797,802)):
                def covered(x,y):
                    return m.gap.schedules(row,m.gap.SLOTS,tx,x,y,m.LIMIT)['covered']
                expected = brute(row,tx)
                if expected:
                    self.assertEqual(m.frontier(covered,tx+3,m.LIMIT),expected)
                else:
                    self.assertFalse(covered(m.LIMIT,m.LIMIT))

    def test_direct_and_strict_boundary(self):
        samples = [(1,517,519,521),(516,518,520,522)]
        for tx in (74,84):
            r = m.direct(tx,samples)
            both = r['earliest']
            self.assertEqual(both,tx+1102)
            self.assertEqual(r['secondReturn'],1267-(84-tx))
            for a,t in ((both-1,both),(both,both-1),(both,both)):
                result = m.gap.schedules(samples[-1],m.gap.SLOTS,tx,a,t,m.LIMIT)
                self.assertEqual(result['covered'],min(a,t)==both)
            self.assertIn((both,both),brute(samples[-1],tx))

    def test_missing_prices(self):
        with self.assertRaises(ValueError):
            m.direct(84,[])
        with self.assertRaises(AssertionError):
            m.direct(84,[(516,519,520,522)])
        with self.assertRaises(ValueError):
            m.least(lambda x:False,2,31)

    def test_broad_control(self):
        for tx in (74,84):
            self.assertTrue(m.a.receive((795,796,797,802),m.gap.SLOTS,tx,109,231,True,
                                         floor=tx+3)['covered'])
            self.assertFalse(m.a.receive((795,796,797,802),m.gap.SLOTS,tx,109,231,True,
                                          floor=tx+2)['covered'])
