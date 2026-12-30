import unittest

from joint import wait_rxpostspan as w


class PostSpan(unittest.TestCase):
    def test_calendar_boundaries(self):
        rows = [(1,100,339),(2,4196,270)]
        self.assertEqual(w.eligibility(rows,1510,4195,1410),[(1,339)])
        self.assertEqual(w.eligibility(rows,1511,4195,1410),[])
        self.assertEqual(w.eligibility(rows,1511,4196,1410),[(2,270)])
        self.assertRaises(ValueError,w.eligibility,rows,1510,4196,1410)

    def test_first_and_following(self):
        self.assertEqual([w.rank(k) for k in range(3)],[1279,1919,1919])
        for k in (3,-1,1.0,False):
            self.assertRaises(ValueError,w.rank,k)
        # Equality at first selection. A discharge is already possible.
        curve = [678]*6
        service = dict(compb=639,overflow=1500)
        def run(cost,off):
            return w.reads(10000,([(1,10000,cost)],[]),service,curve,curve,
                           11246,off-w.rx.GAP,[240]*6)
        self.assertEqual(run(339,11246)['byRun'][0],1279)
        self.assertRaises(ValueError,run,340,11246)
        self.assertEqual(run(340,11247)['byRun'][0],1135)

    def test_b28152(self):
        first = w.grid.TIMES[0]
        flags = w.grid.calendar(5177109,5193692)
        service = dict(compb=1434,overflow=1520)
        curve = [607,609,611,741,798,800]
        inside = [240,242,244,349,406,408]
        def run(owners):
            return w.reads(first,flags,service,curve,curve,5185113,5180364,owners)
        self.assertEqual(run(inside)['byRun'],[1212,1424,1563])
        self.assertRaises(ValueError,run,None)
        self.assertRaises(ValueError,run,curve)

    def test_second_timer(self):
        first = w.grid.TIMES[2]
        flags = w.grid.calendar(5486446,5504692)
        service = dict(compb=1212,overflow=1297)
        single = [385,387,388,519,576,578]
        wide = [555,557,558,734,791,793]
        def run(second):
            return w.reads(first,flags,service,wide,single,second,5487977,
                           [240,242,244,349,406,408])
        self.assertEqual(run(5492060)['byRun'],[1159,1417,1556])
        self.assertRaises(ValueError,run,first+1246)
