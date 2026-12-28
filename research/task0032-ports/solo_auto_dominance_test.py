"""Check curve dominance independently on every point of small grids."""
from itertools import product
from random import Random
import unittest

import solo_auto_dominance as d


class Groups(unittest.TestCase):
    def test_grid(self):
        rand = Random(2995)
        for _ in range(120):
            rows = []
            sets = {}
            domain = set(product(range(1,9),repeat=2))
            for k in range(rand.randrange(1,11)):
                pts = set(rand.sample(sorted(domain),rand.randrange(8)))
                valid = {(i,j) for i,j in domain if any(x<=i and y<=j for x,y in pts)}
                pts = sorted((i,j) for i,j in valid if (i-1,j) not in valid and (i,j-1) not in valid)
                rows.append([k%4,k,1,pts])
                sets[k]=valid
            common = d.reduce_curves(rows,1)
            hardest = {k for g in common['limiting'] for pc,k in g['pairs']}
            self.assertEqual(hardest,{k for k,s in sets.items() if s and not any(
                other and other<s for other in sets.values())})
            self.assertEqual(set(common['unresolved']),{(k%4,k) for k,s in sets.items() if not s})
            valid = domain.intersection(*(s for s in sets.values() if s))
            pts = common['sufficientExceptUnresolved']
            self.assertEqual(valid,{(i,j) for i,j in domain if any(x<=i and y<=j for x,y in pts)})

    def test_special(self):
        rows = [('x','a',17,[(12,20)]),('x','b',3,[(9,3)]),('y','c',1,[])]
        group = d.summarize(dict(byPair=rows,allSufficient=[]),1)
        self.assertEqual(group['common']['unresolved'],[('y','c')])
        self.assertEqual(group['common']['limiting'][0]['pairs'],[('x','a')])
        with self.assertRaises(AssertionError):
            d.summarize(dict(byPair=rows,allSufficient=[(12,20)]),1)

    def test_duplicate_and_invalid(self):
        for bad in ([(6,7),(7,7)],[(1,100)],[(7,d.LIMIT+1)]):
            with self.assertRaises(AssertionError):
                d.reduce_curves([('a','x',1,bad)],6)
        with self.assertRaises(AssertionError):
            d.summarize(dict(byPair=[('x','y',1,[(6,1)])]*2,allSufficient=[(6,1)]),6)


if __name__=='__main__':
    unittest.main()
