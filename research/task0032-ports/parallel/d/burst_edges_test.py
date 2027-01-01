"""Enumerate all phases and test simultaneous arrivals at each observable edge."""
import unittest
from parallel.d import burst_edges as d


class FirstBurst(unittest.TestCase):
    def split(self,pause=0):
        return d.split(d.FIRST,d.Q,134770908,134770992,33,82,pause=pause)

    def test_exact(self):
        result=self.split()
        self.assertEqual([x[2] for x in result['ends']],[127,49,2,556])
        self.assertEqual(result['margin'],381)
        self.assertEqual(result['picks'],[134770875,134770959])
        self.assertEqual(result['returns'],[134770957,134771041])
        self.assertLess(d.ARM,result['ends'][1][1])

    def test_all_phases(self):
        clocks=134770908,134770957,134770959
        for pause in (0,1,126,127,128,175,176,177,178,500):
            rows=self.split(pause)['ends']
            for start in range(d.FIRST,d.Q+1):
                which=sum(start+640+pause>t for t in clocks)
                self.assertEqual([i for i,row in enumerate(rows)
                                  if row and row[0]<=start<=row[1]],[which])

    def test_outside(self):
        for shift in (-2,5):
            with self.assertRaises(ValueError):
                d.split(d.FIRST,d.Q,134770908,134770992+shift,33,82)
        with self.assertRaises(ValueError):
            d.split(d.FIRST-381,d.Q,134770908,134770992,33,82)
        with self.assertRaises(ValueError):
            self.split(-1)

    def test_other_arms(self):
        q=d.printed()
        self.assertEqual(q['n91']['age'],66)
        self.assertEqual(q['n91']['nextEndAfterBed'],545892)
        self.assertEqual(q['n107']['afterEmptyTX'],1859)
