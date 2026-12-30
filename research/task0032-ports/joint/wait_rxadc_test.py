import unittest
from joint import wait_rxadc as r


class Publication(unittest.TestCase):
    def test_positions(self):
        rows = r.results(925)
        self.assertEqual(rows['at57'],1279)
        self.assertEqual(rows['at58'],[601,1279,1265,1251,1572])
        self.assertEqual(rows['at59Both'],[307,985,971,957,1278])
        self.assertEqual(rows['at59AtMostOne'],1184)

    def test_displaced_slots(self):
        old = (601,602,603,925)
        for m in range(1,4):
            prices = r.modes(m,0,0,r.t.STEP-r.t.READ,old)
            for h in range(m+1):
                self.assertEqual(prices[h+1],old[h]+max(
                    r.FG[j]+r.b.FRESH[q] for j in range(m+1) for q in range(m+1)
                    if j+q+h<=m))
        for m in (0,-1,4,True):
            self.assertRaises(ValueError,r.modes,m,0,0,0,old)

    def test_controls(self):
        self.assertEqual(r.results(932)['at59Both'][-1],1285)
        self.assertEqual(r.results(927)['at59Both'][-1],1280)
        self.assertGreater(r.t.carry.case(55,2)[0],1279)
        self.assertEqual(r.results(925)['at58NoResume'],1279)
        self.assertGreater(r.results(818)['at58'][-1],1279)

    def test_deadline(self):
        self.assertEqual(min(r.t.epoch.cadence.cadence()),6002)
        self.assertLess(1153+3*1567,6002)
        self.assertGreater(1153+4*1567,6002)
