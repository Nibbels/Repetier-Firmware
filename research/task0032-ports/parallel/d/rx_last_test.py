"""Check the horizon bootstrap and independent nested budget allocation."""
from itertools import product
import unittest
from parallel.d import rx_last as r, wrap_current_test


class LastTests(unittest.TestCase):
    def setUp(self):
        f = wrap_current_test.CurrentTests()
        f.setUp()
        self.graph = f.curves
        self.rows = r.bounds(self.graph)

    def test_orders(self):
        self.assertEqual([row['reti'] for row in self.rows.values()],
                         [12246,12337,13752,15086])
        self.assertEqual([c['bound'] for c in self.rows['fixed36Pair']['details']],
                         [12251,11799])
        self.assertEqual([v['end'] for v in self.rows['fixed36']['details'][0]['rows']],
                         [8411,10289,12160])
        self.assertEqual([v['end'] for v in self.rows['fixed36']['details'][1]['rows']],
                         [7959,10265,11711])

    def test_exhaustive(self):
        fg,_,prefix,suffix = self.graph
        for row in self.rows.values():
            for case in row['details']:
                for v in case['rows']:
                    m,k = v['m'],v['kT']
                    values = (suffix[i]+sum(prefix[x] for x in lengths)
                              for i in range(v['kOld']+1)
                              for lengths in product(range(3,k+1),repeat=m)
                              if sum(lengths)+i<=k)
                    self.assertEqual(max(values),v['parts'])
                    self.assertEqual(v['end'],case['common']+max(0,v['parts'])+
                                     fg[v['kF']]+400*m+404)

    def test_phase(self):
        for x in range(16384):
            b = 0 if x%4096==64 else (64-x)%4096
            # One possible B at the cut, none pending from any earlier cell.
            self.assertLessEqual(len(range(b,12288,4096)),3)
            self.assertLessEqual(len(range(b,15500,4096)),4)
        self.assertLess(3952-112,4096-64)
        self.assertLess(15500,16384-64)

    def test_horizon(self):
        self.assertEqual(r.window(self.graph,36,12252,1402,1)['selection'],12251)
        with self.assertRaisesRegex(ValueError,'horizon'):
            r.window(self.graph,36,12251,1402,1)
        with self.assertRaisesRegex(ValueError,'third passage'):
            r.window(self.graph,36,12289,1402,1)
        with self.assertRaises(ValueError):
            r.window(self.graph,36,12288,1402,2)
        with self.assertRaises(ValueError):
            r.window(self.graph,18,15500,1402,0)
        self.graph[0][-1]+=1
        with self.assertRaises(AssertionError):
            r.bounds(self.graph)
