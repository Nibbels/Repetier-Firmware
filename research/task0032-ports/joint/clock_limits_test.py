"""One-clock boundaries, unknown timings and duplicate rows."""
import unittest
from joint import clock_limits as clock


class Age(unittest.TestCase):
    def test_mix(self):
        rows = [['p','a',5,[[1387,1387],[2531,1]]],['q','b',1,[[1,1]]],['r','c',9,[]]]
        info = dict(pairs=3,unresolved=[['r','c']],sufficientExceptUnresolved=rows[0][-1])
        first,last = clock.limits(rows,info,1)
        self.assertEqual(first,(1387,1387,dict(wait=[1083,935],step=[1157,934],dir=[1357,1190])))
        self.assertEqual(last,(2531,1,dict(wait=[None,None],step=[13,None],dir=[213,46])))
        for bad in (dict(unresolved=[]),dict(sufficientExceptUnresolved=[[1387,1386],[2531,1]])):
            self.assertRaises(AssertionError,clock.limits,rows,info|bad,1)
        self.assertRaises(AssertionError,clock.limits,[rows[0],*rows],info|dict(pairs=4),1)

    def test_only_unresolved(self):
        rows = [['p','a',5,[]]]
        info = dict(pairs=1,unresolved=[['p','a']],sufficientExceptUnresolved=[[1450,1]])
        self.assertEqual(clock.limits(rows,info,1450),[])
        self.assertRaises(AssertionError,clock.limits,rows,info,1)


if __name__=='__main__':
    unittest.main()
