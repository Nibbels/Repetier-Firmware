"""Cross-check all possible earlier jobs and the two-opening cutoff."""
import unittest
from itertools import product

import networkx as nx
from joint import step_clock as sc


class GrantClock(unittest.TestCase):
    def test_orders(self):
        for entry in (170,196,198):
            result = sc.limits(entry)
            worst = {}
            for q in range(4):
                charges = {'B':(728,837,797,797)[q],'O':85,'R':82}
                for prev,cost in [('timer',96),('pwm',837),('other',231)]:
                    for jobs in product('BOR',repeat=3):
                        if (jobs.count('B')+int(prev=='pwm')>1 or jobs.count('O')>1
                                or jobs.count('R')==3 or ('B' in jobs and 'O' in jobs and q)):
                            continue
                        t = cost+1+entry+4+177+sum(charges[j] for j in jobs)
                        worst[prev] = max(worst.get(prev,0),t)
            self.assertEqual(result['clock'],worst)
        self.assertEqual(worst,dict(timer=1477,pwm=1466,other=1612))
        self.assertEqual(sc.limits()['pwmSpan'],3575)
        for kwargs in (dict(entry=199),dict(tail=1293),dict(after=232)):
            self.assertRaises(AssertionError,sc.limits,**kwargs)

    def test_tail(self):
        start,a,b,c,d,end = ((p,) for p in (1,2,3,4,5,0xe6a2))
        g = nx.DiGraph([(start,a),(a,b),(b,c),(b,d),(d,c),(c,end)])
        def length(u,v):
            return 7 if u==d else 1
        self.assertEqual(sc.suffix(g,start,{start,d,end},length,5),14)
        self.assertEqual(sc.suffix(g,start,{start,b,d,end},length,5),15)
        # One bypass avoiding two compulsory openings invalidates the proof.
        g.add_edge(start,c)
        self.assertRaises(AssertionError,sc.suffix,g,start,{start,d,end},length,5)


if __name__=='__main__':
    unittest.main()
