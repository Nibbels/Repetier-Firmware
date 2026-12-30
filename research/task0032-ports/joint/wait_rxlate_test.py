from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxlate as l


class Late(TestCase):
    def setUp(self):
        self.paths = dict(idle=dict(full=863,ret=[313,314,315,316,317]),
                          resume=dict(full=805,ret=[230,231,232,584,585]),
                          retry=dict(full=836,ret=[273,274,275,276,277]),
                          retire=dict(full=987,ret=[285,290,291,292,294]))
        for key,row in self.paths.items():
            row.update(minimum=17 if key=='retire' else 10,old=[352,353,374,375,376],
                       fresh=[202,203,204,218,219] if key=='resume' else [170,171,172,233,234])

    def test_age(self):
        self.assertEqual((l.FLAG,l.OFLAG),(99034,98970))
        row = l.response(self.paths)
        self.assertEqual(row['cutoff'],98080)
        self.assertEqual(row['byRun'],[1228,1834,1918])
        self.assertEqual(row['unrestrictedFirst'],1485)
        self.assertEqual(row['withoutOld'],1200)

    def test_boundary(self):
        self.assertEqual(l.response(self.paths,496)['byRun'][2],1919)
        self.assertEqual(l.response(self.paths,497)['byRun'][2],1920)
        self.assertEqual(l.response(self.paths,517)['byRun'][2],1940)
        for price in (-1,0,False,495.0):
            self.assertRaises(ValueError,l.response,self.paths,price)

    def test_horizon(self):
        self.assertEqual(l.horizon(self.paths,36),dict(b=1376,o=1457,wall=5178,lag=5468,
                                                       firstWaitPaidEarliest=118613))
        self.assertRaises(AssertionError,l.horizon,self.paths,48)
        with patch.object(l,'END',118613):
            self.assertRaises(AssertionError,l.horizon,self.paths,36)

    def test_pending(self):
        rem = 100001
        for top,after in ((32768,67232),(32768,34463),(34462,0)):
            self.assertEqual(l.w.batch.remaining(rem,top,True),rem)
            rem = l.w.batch.remaining(rem,top,False)
            self.assertEqual(rem,after)
