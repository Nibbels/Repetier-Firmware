"""Cross-check the lower TOP calculation and the critical B case."""
import unittest

import networkx as nx
from joint import step_prior_top as p


class PriorTop(unittest.TestCase):
    def test_contexts(self):
        # The same PC occurs with two distinct return stacks. Only the
        # first has a short prefix. Only the second has a short suffix.
        h = nx.DiGraph()
        pc = [0xe5ba,*p.SAMPLES]
        for j,mark in enumerate(p.MARKS):
            for t,tail in ((200+j,900),(600+j,200)):
                u = len(pc)
                pc.append(mark)
                h.add_weighted_edges_from([(0,u,t),(u,1,tail),(u,2,tail+60)])
        for k,(sample,guard) in enumerate(p.SAMPLES.items()):
            for j,mark in enumerate(p.MARKS):
                prices = [nx.path_weight(h,path,'weight') for path in nx.all_simple_paths(h,0,k+1)
                          if mark in [pc[u] for u in path]]
                result = p.floors(h,0,pc)[k][j]
                self.assertEqual(result,min(prices)+guard+8-4)
                self.assertEqual(result,800+j+k*60+guard+4)
                self.assertGreater(result,200+j+200+k*60+guard+4)

    def test_boundaries(self):
        a = [936,932,994,939,935,939,932,798,886]
        regular = [a,[v+68 for v in a]]
        advance = [[v+77 for v in row] for row in regular]
        r = p.summary(regular,advance)
        self.assertEqual((r['top'],r['active'],r['advance']),(932,798,963))
        self.assertLess(929,r['top'])
        self.assertLessEqual(r['top']-8,929)
        self.assertLess(783,r['active'])
        a[1] = 929
        self.assertRaises(AssertionError,p.summary,regular,advance)

    def test_phases(self):
        clock = p.step_third_clock
        for rx,h in ((691,1523),(968,1206)):
            self.assertTrue(clock.histories(rx,h,top=929))
            self.assertFalse(clock.histories(rx,h,top=930))
            for top in (932,963):
                self.assertFalse(clock.unresolved(rx,h,top=top,z_age=0))
                self.assertTrue(clock.unresolved(rx,h,top=top,z_age=-1))
            self.assertTrue(clock.histories(rx,h,top=798))

    def test_samples(self):
        for d in (128,160):
            for x in range(61000):
                # SUBI then SBCI removes 0xff80 or 0xff60 modulo 65536.
                floor = (x-(0xff00+256-d))&65535
                self.assertEqual(floor,x+d)
                for request in (0,floor-1,floor,floor+1,65535):
                    actual = floor if floor>=request else request
                    self.assertGreaterEqual(actual,x+d)


if __name__=='__main__':
    unittest.main()
