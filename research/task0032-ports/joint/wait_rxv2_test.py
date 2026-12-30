from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxv2 as v


class FirstPacket(TestCase):
    def setUp(self):
        self.wide = dict(fresh=[202,203,204,233,234,855,856],
                         old=[661,662,683,684,685,855,856],ret=[671,672,673,1160,1161,1296,1297])
        self.fixed = dict(fresh=[202,203,204,233,234,546,547],
                          old=[352,353,374,375,376,546,547],ret=[313,314,315,584,585,629,630])

    def test_start(self):
        self.assertEqual(v.prior(self.wide),dict(o=2316,b=[2305,6395,10677],tail=37))
        self.assertEqual(v.prior(self.fixed)['tail'],0)
        self.assertEqual(v.checks(self.wide,self.fixed)['openZ'],[1243,1255])
        with patch.object(v.poll,'WARM',2700):
            self.assertRaises(AssertionError,v.prior,self.wide)

    def test_deadline(self):
        report = v.checks(self.wide,self.fixed)
        self.assertEqual(report['byRun'],[1279,1616,1699])
        self.assertEqual([k for k,t in enumerate(report['ages'],1) if t==1279],[10,11,12])
        self.fixed['ret'][0] += 1
        self.assertEqual(v.window(self.fixed,10,1,0,True),(1280,1279))
        self.assertRaises(AssertionError,v.checks,self.wide,self.fixed)

    def test_prices(self):
        self.assertEqual([f for f,_,_ in v.flags()],[666,730,4826,8922,13018,17050,17114,21210,25306])
        for timer,quiet,want in ((self.fixed,False,[3,4,5,10,11,12,22]),
                                 (self.wide,True,[3,4,5,10,11,12,16,17,18,22])):
            cases = [v.window(timer,j,1,v.prior(timer)['tail'],quiet) for j in range(22)]
            self.assertEqual([i for i,(t,bound) in enumerate(cases,1) if t>bound],want)

    def test_limits(self):
        for k,n in ((0,0),(0,4),(22,1),(21,2),(True,1)):
            self.assertRaises(ValueError,v.window,self.fixed,k,n,0,True)
        for m,t in ((-1,0),(7,0),(1,86),(1,True)):
            self.assertRaises(ValueError,v.latency,self.fixed,m,t)
        with patch.object(v.poll,'WRITE',1200):
            self.assertRaises(AssertionError,v.window,self.fixed,21,1,0,True)
