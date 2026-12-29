"""Cross-check the sweep against explicit rectangular coverage."""
from itertools import product
import unittest

from joint import ages, window


class Curves(unittest.TestCase):
    def test_grid(self):
        curves = ([[1,4],[2,2],[4,1]],[[2,4],[4,2]],[[3,1]],[[1,3]],[[1,1]])
        for x,y in product(curves,repeat=2):
            rows = [('tx','fg',1,x),('tx','other',2,y)]
            result = ages.envelope(rows)
            for a,t in product(range(1,6),repeat=2):
                def holds(curve):
                    return any(a>=v and t>=w for v,w in curve)
                self.assertEqual(holds(result),holds(x) and holds(y))

    def test_missing(self):
        row = ('tx','fg',1,[[1,1]])
        for pairs in ([row,row],[('tx','fg',1,[])],[('tx','fg',0,[[1,1]])]):
            with self.assertRaises(ValueError):
                ages.envelope(pairs)
        self.assertEqual(ages.envelope([]),[[1,1]])

    def test_early_entry(self):
        window.early_entry()


if __name__=='__main__':
    unittest.main()
