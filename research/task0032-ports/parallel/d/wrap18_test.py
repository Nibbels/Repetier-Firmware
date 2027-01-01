"""Arithmetic and allocation controls for the 1f6acee1 regular graph curves."""
from hashlib import sha256
from itertools import product
import json
import unittest

from parallel.d import wrap18, wrap_current_test


class ShortTests(unittest.TestCase):
    def setUp(self):
        fixture = wrap_current_test.CurrentTests()
        fixture.setUp()
        self.proof = fixture.curves
        self.assertEqual(sha256(json.dumps(self.proof).encode()).hexdigest(),wrap18.CURVES)

    def test_graph_prices(self):
        result = wrap18.windows(self.proof)
        self.assertEqual([result[k]['bound'] for k in ('direct','prior','ack')],
                         [3952,3271,15334])
        self.assertEqual(result['carry'],115)
        self.assertEqual([r['bound'] for r in result['direct']['rows']], [3946,3952])
        for name,h,b,a in (('direct',4032,0,4),('prior',8128,1,7),('ack',16384,4,13)):
            row = result[name]
            self.assertEqual((row['h'],row['b'],row['rows'][-1]['a']),(h,b,a))
            for case in row['rows']:
                self.assertEqual([q['m'] for q in case['returns']],list(range(b//2+1)))
        entries = result['ack']['rows'][0]['returns']
        self.assertEqual([(r['kT'],r['kF'],r['split'],r['bound']) for r in entries],
                         [(21,23,2027,11037),(22,22,4054,13462),(23,21,5529,15334)])

    def test_exhaustive_split(self):
        _,_,prefix,suffix = self.proof
        for passes in range(3):
            for budget in range(3*passes,24):
                for last in {0,budget,min(budget,19)}:
                    brute = max(suffix[k]+sum(prefix[i] for i in fresh)
                                for k in range(last+1)
                                for fresh in product(range(3,budget+1),repeat=passes)
                                if k+sum(fresh)<=budget)
                    self.assertEqual(wrap18.split(suffix,prefix,budget,last,passes),brute)
        self.assertEqual(suffix[9]+prefix[10]+prefix[4],5529)
        for args in ((24,19,2),(5,5,2),(23,19,3),(20,21,1)):
            with self.assertRaises(ValueError):
                wrap18.split(suffix,prefix,*args)

    def test_gate_requires_strict_gap(self):
        self.assertEqual(wrap18.spacing(18,1132),(1318,1169))
        self.assertEqual(wrap18.spacing(18,1166),(1318,1169))
        for args in ((17,1132),(18,1167),(18,1402),(0,1132),(255,1132)):
            with self.assertRaises(ValueError):
                wrap18.spacing(*args)

    def test_third_a_requires_strict_gap(self):
        self.proof[1][3:] = [2*1318-2*236]*21
        with self.assertRaises(AssertionError):
            wrap18.windows(self.proof)

    def test_compare_equality_fails(self):
        fg = self.proof[0]
        fg[10:] = [q+4032-3952 for q in fg[10:]]
        with self.assertRaisesRegex(ValueError,'OCR0B'):
            wrap18.windows(self.proof)

    def test_ack_equality_fails(self):
        fg = self.proof[0]
        fg[21:] = [q+16384-15334 for q in fg[21:]]
        with self.assertRaisesRegex(ValueError,'Overflow'):
            wrap18.windows(self.proof)


if __name__ == '__main__':
    unittest.main()
