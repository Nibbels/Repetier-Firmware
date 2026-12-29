from collections import Counter
from itertools import product
import unittest

from joint import wait_below as b


class SmallCorrection(unittest.TestCase):
    def test_domain(self):
        for d in (0,-321,321,True,1.0):
            with self.assertRaises(ValueError):
                b.earlier(d,0)
        for counter in (-1,71,True):
            with self.assertRaises(ValueError):
                b.earlier(1,counter)

    def test_distance_and_tie_coverage(self):
        rows = [(args,cfg) for args in product(range(1,11),(False,True),(False,True),(False,True))
                for cfg in b.cases(args)]
        self.assertEqual(len(set(rows)),len(rows))
        self.assertEqual(len(rows),6899)
        self.assertEqual({d for _,(d,_,_) in rows},set(range(-320,321))-{0})
        self.assertEqual(Counter(lag for _,(_,_,lag) in rows),{0:3120,1:3747,2:8,3:8,4:8,5:8})
        for d in b.PROBE:
            self.assertEqual(sum(v==d and lag<2 for _,(v,_,lag) in rows),480)

    def test_first_cli_always_precedes_match(self):
        cli,entry = set(),set()
        for d,counter,defer in product(range(1,321),range(71),(False,True)):
            r = b.times(d,counter,defer)
            self.assertEqual(r,b.times(-d,counter,defer))
            self.assertEqual(r['left'],max(counter-2,0))
            self.assertEqual(r['cli']-r['heater'],40)
            self.assertEqual(r['cli'],(29 if d<=15 else 15)-int(counter>0))
            self.assertEqual(r['pc'],0xe414 if defer else 0xe456)
            cli.add(r['cli'])
            entry.add(r['second'])
        self.assertEqual(cli,{14,15,28,29})
        self.assertEqual((min(entry),max(entry)),(380,397))
        self.assertLess(max(cli),40)
        self.assertGreater(min(entry),40)
