import unittest
from joint import wait_rxtimeline as t


class Timeline(unittest.TestCase):
    def test_return(self):
        wall = t.wall()
        self.assertEqual(wall,dict(last=1984,reti=2667,lookback=1919))
        self.assertLess(wall['last']+wall['lookback'],t.b.poll.GRID)
        self.assertEqual(wall['reti'],t.epoch.BOUND)

    def test_grid(self):
        short,long = t.profile(6),t.profile(11)
        self.assertEqual([len(a) for a in short],[16,4])
        self.assertEqual([len(a) for a in long],[10,3])
        self.assertTrue(all(set(a)<set(b) for a,b in zip(long,short)))
        self.assertEqual(short[1],[33,57,58,59])
        self.assertEqual(long[1],[57,58,59])
        for a,b in zip(t.carry.profile(),short):
            self.assertTrue(all(p in b for p in a['open'] if (p-a['position'])*640>=17994))

    def test_initial_and_late_cuts(self):
        for pos in (5,6,7,11,13,18,19,24,25,26,30,32):
            self.assertLessEqual(t.first(pos-1),1279)
        for pos in (12,31,44,45,50):
            self.assertGreater(t.first(pos-1),1279)

    def test_next_timer_tie(self):
        # Increase the preceding B allowance to keep the independent
        # flag-origin bound from dominating this boundary test.
        jobs = [(0,80),(64,355)]
        cut = 3001-(73+603+372+80+355)
        early = [(-1400,355)]
        self.assertEqual(t.crossing(cut-1,jobs,early),3001-cut)
        self.assertEqual(t.crossing(cut,jobs,early),3001-cut+t.b.FRESH[2])

    def test_ranges(self):
        for k in (-1,52,True):
            self.assertRaises(ValueError,t.first,k)
        self.assertRaises(ValueError,t.profile,12)
