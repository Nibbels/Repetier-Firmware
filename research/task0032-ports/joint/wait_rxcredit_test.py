from unittest import TestCase

from joint import wait_rxcredit as c


class Credit(TestCase):
    def setUp(self):
        self.rows = [(f,f,f+623) for f in range(2127,71150,3001)]+[(71150,71150,71976)]
        self.limits = dict(b=1376,o=1457)
        self.seed = dict(lastPublication=26880,upper=350,wrap=127771904)
        self.fees = [799,800,803,1070,1072]

    def test_idle_deadline(self):
        decision = c.departure(self.rows,5178)
        self.assertEqual(decision['otherwiseBy'],79974)
        self.assertEqual((decision['debt'],decision['earliestSecond']),(67232,171151))
        self.assertEqual(c.departure(self.rows,5604)['otherwiseBy'],80400)
        self.assertRaises(AssertionError,c.departure,self.rows,5605)

    def test_wrong_cut(self):
        self.assertRaises(ValueError,c.departure,self.rows[:-1],5178)
        self.assertRaises(ValueError,c.departure,self.rows+[(74151,74151,74900)],5178)
        for row in ((2128,2128,2580),(2127,2127,3967),(2127,2126,2600)):
            self.assertRaises(AssertionError,c.departure,[row]+self.rows[1:],5178)

    def test_publication(self):
        shift = c.departure(self.rows,5178)
        result = c.clocks(self.seed,self.limits,shift,self.fees,354)
        self.assertRaises(AssertionError,c.clocks,self.seed,self.limits,shift,self.fees,356)
        self.assertEqual(result['publication'],[998,1081,1167])
        self.assertEqual(result['ordinary'],[1276,1625,1709])
        self.assertEqual((result['start'],result['stop']),(97148,102329))
        for update in (dict(nextFlag=102329),dict(retiredBy=97148)):
            self.assertRaises(AssertionError,c.clocks,self.seed,self.limits,shift|update,self.fees,354)
        self.assertRaises(AssertionError,c.clocks,self.seed|dict(upper=391),self.limits,shift,self.fees,354)
        self.assertRaises(AssertionError,c.clocks,self.seed,self.limits|dict(o=1456),shift,self.fees,354)

    def test_projection(self):
        starts = [(i,c.v.C+10000+j*15000,c.v.C+24080+j*15000) for j,i in enumerate(range(15,25))]
        received = [[0,0]]*68+[[f+j*640,0] for _,f,t in starts for j in range(1,23)]
        log = dict(packets=starts,received=received)
        self.assertEqual(c.observed(log,151400)['count'],208)
        self.assertRaises(AssertionError,c.observed,log,151399)
        self.assertRaises(AssertionError,c.observed,log,152040)
        received[68][0] += 1
        self.assertRaises(AssertionError,c.observed,log,151400)
