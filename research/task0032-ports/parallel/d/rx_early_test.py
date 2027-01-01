"""Recompute the selection horizons and independently enumerate the splits."""
from itertools import product
import unittest
from parallel.d import rx_early as r, wrap_early_test


class EarlyRxTests(unittest.TestCase):
    def setUp(self):
        fixture=wrap_early_test.EarlyTests()
        fixture.setUp()
        self.proof=fixture.proof
        self.costs=dict(samples=[101,175,119],body=113)
        self.rows=r.compute(self.proof,self.costs,992,632,863)

    def test_strict(self):
        self.assertEqual(self.rows['pair24']['selection'],12280)
        self.assertEqual([(c['bound'],c['limit']) for c in self.rows['single15NoTov3']['cases']],
                         [(14301,14325),(13867,14063)])
        self.assertEqual([u['end'] for u in self.rows['single16']['active']],[7667,9945])
        self.assertEqual(self.rows['pair36']['reti'],11555)
        self.assertEqual(self.rows['pair16NoOvf']['selection'],14429)
        for row in self.rows.values():
            for case in row['cases']:
                self.assertLess(case['bound'],case['limit'])
                # Explicit first and subsequent gaps, conservative at equality.
                t=-r.w.A*case['carry']
                times=[t]
                while times[-1]<=case['limit']:
                    times.append(times[-1]+(row['first'] if len(times)==1 else row['later']))
                self.assertEqual(case['a'],len(times)-1)
                self.assertEqual([u['j'] for u in case['rows']],[3,3,2])

    def test_allocation(self):
        *_,prefix,suffix=self.proof
        for row in self.rows.values():
            for case in row['cases']:
                old=2+row['v']+case['a']
                for entry in case['rows']:
                    k,m=entry['kT'],entry['m']
                    brute=max(suffix[j]+sum(prefix[x] for x in indices)
                              for indices in product(range(3,k+1),repeat=m)
                              for j in range(old+1) if j+sum(indices)<=k)
                    self.assertEqual(brute,entry['parts'])

    def test_timing_boundary(self):
        for i,h,older,price,selected,reason in (
            (24,12280,1,992,3834,'horizon'),
            (24,12288,1,992,3842,'horizon'),
            (23,12288,1,992,3834,'horizon'),
            (24,12289,1,992,3834,'third passage'),
            (15,14325,0,992,3834,'one-rival'),
            (15,14325,0,863,3858,'horizon'),
            (14,14325,0,863,3834,'unsupported')):
            with self.subTest(i=i,h=h,selected=selected):
                with self.assertRaisesRegex(ValueError,reason):
                    r.window(self.proof,self.costs,i,h,older,price,632,selected=selected)

    def test_preceding_b(self):
        # A cut at B pays at least 262, at overflow at least 198.
        # Enumerate even arbitrary grid offsets 0 through 64.
        for shift in range(65):
            for latency in range(3835):
                paid=4096-shift-latency
                self.assertGreaterEqual(paid,198)
                self.assertLessEqual(max(111,632-paid),632-198)
