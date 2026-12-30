from itertools import permutations, product
from unittest import TestCase

import networkx as nx

from joint import wait_activegap as gap


def reference(fg,fresh,tx,a,t,quiet):
    """Check all service permutations on separate absolute instruction clocks."""
    for order in set(permutations('ATRRR')):
        next_slots = [tx+501+v for v in fg]
        reads = 0
        for service in order:
            arrival = next_slots.pop(0)
            if arrival>=quiet:
                return False
            if service=='T':
                if arrival<t:
                    break
                next_slots = [arrival+v for v in fresh]
            elif service=='A':
                if arrival<a:
                    break
                next_slots = [v+231 for v in next_slots]
            else:
                reads += 1
                if arrival+33>=(reads+1)*640:
                    return False
                if arrival+82<reads*640:
                    break
                next_slots = [v+82 for v in next_slots]
    return True


class ActiveGap(TestCase):
    def test_orders(self):
        for v,tx,a,t,quiet in product(gap.d.BED,(74,84),(1,1181,1182,1183,1338,2033),
                                      (1,1101,1102,1122,1123),(1532,1904)):
            for points in (gap.CAP[v][:4],gap.active.slow.openings(v,False)):
                args = (points,gap.SLOTS,tx,a,t,quiet)
                self.assertEqual(gap.schedules(*args)['covered'],reference(*args),args)

    def test_history(self):
        for mode,limit in zip(('absent','plain','sync'),(2033,1338,1183)):
            r = gap.bounds(2129,42,mode)
            self.assertEqual(r['earliestA'],limit)
            self.assertEqual(r['rx'],3)
        for t in (1,556,557,1196,1197,1836,1837,2129):
            count = sum(1+k*640<=t+84 for k in range(1,5))
            self.assertEqual(gap.bounds(t,42,'plain')['rx'],count)

    def test_timer_floor(self):
        for now,threshold in ((False,1123),(True,1102)):
            points = gap.active.slow.openings(0xe438,now)
            run = lambda k:gap.schedules(points,gap.SLOTS,84,1338,k,1904)
            self.assertTrue(run(threshold)['covered'])
            self.assertFalse(run(threshold-1)['covered'])

    def test_shorter_history(self):
        points = gap.CAP[gap.GATE][:4]
        run = lambda a,q:gap.schedules(points,gap.SLOTS,84,a,1,q)
        current = run(gap.bounds(2129,42,'sync')['earliestA'],1904)
        self.assertEqual((current['covered'],current['first'],current['last']),(True,1214,1781))
        self.assertFalse(run(gap.bounds(2129,44,'sync')['earliestA'],1904)['covered'])
        self.assertFalse(run(1183,1781)['covered'])
        self.assertTrue(run(1183,1782)['covered'])

    def test_phases(self):
        # Build the B event times directly from the first wrap in the period.
        common = []
        for o in range(1,16385):
            ticks = range(o+64-5*4096,o+64+1,4096)
            future = min(t for t in ticks if t>0)
            if min(o,future)>=1532 and any(-2129<t<=0 for t in ticks):
                common.append(min(o,future))
        self.assertEqual(gap.phases(2129),dict(count=len(common),earliest=min(common)))
        self.assertEqual((len(common),min(common)),(8516,1904))

    def test_all_predecessors(self):
        g = nx.DiGraph([((1,),(3,)),((2,),(3,)),((3,),(4,))])
        price = lambda u,v:u[0]
        self.assertEqual(gap.suffix(g,{(4,)},set(),price,2),[3,5])
        self.assertRaises(AssertionError,gap.suffix,g,{(4,)},{(1,)},price,2)
        self.assertRaises(AssertionError,gap.suffix,g,{(4,)},set(),price,3)
        g.add_edge((0x2ee72,),(3,))
        self.assertRaises(AssertionError,gap.suffix,g,{(4,)},set(),price,2)

    def test_input(self):
        for a in (True,0,4032,3.14):
            self.assertRaises(ValueError,gap.phases,a)
        for args in ((2130,42,'plain'),(2129,-1,'plain'),(2129,42,'none')):
            self.assertRaises(ValueError,gap.bounds,*args)
        for prices in ((1,2,3),(1,2,2,3),(1,3,2,4)):
            self.assertRaises(ValueError,gap.schedules,prices,gap.SLOTS,84,1,1,1532)
        self.assertRaises(ValueError,gap.check,None,None,[],None)
