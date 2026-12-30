import unittest

from joint import wait_rxturnearly as e, wait_rxturngrid as g


class Early(unittest.TestCase):
    def setUp(self):
        self.first=g.TIMES[11]
        t=self.first
        self.cal=g.calendar(t-3200,t+15359)
        self.front=[170,171,173,175,177,179]
        self.owner=dict(minimum=240,read=[527,581],arm=[553,607],minAfterRead=900,
                        old=[240,242,244,349,406,408],fresh=[170,171,172,349,406,408],
                        ret=[215,217,218,219,220,221])
        self.clock=dict(flags=[t-1755,t+1539],pulse=t-1228,inside=self.owner['old'],
                        wide=[555,557,558,734,791,793],
                        service=dict(compa=894,compb=1212,overflow=1297))

    def stop(self,cap=2250):
        return e.prefix(self.first,self.cal,{'base':self.owner},self.front,self.clock,cap)

    def test_credit(self):
        stop=self.stop()
        self.assertEqual(stop['work'],2181)
        self.assertEqual(stop['latest']-self.first,3042)
        result=e.reads(self.first,self.cal,self.clock,stop)
        self.assertEqual(result['critical'],[[5,1188],[6,1025]])
        self.assertEqual(result['byRun'],[1188,1485,1569])

    def test_strict_budget(self):
        with self.assertRaises(ValueError):
            self.stop(2181)
        self.assertEqual(self.stop(2182),self.stop())
        with self.assertRaises(ValueError):
            self.stop(3294)

    def test_previous_compb(self):
        stop=self.stop()
        self.clock['service']['compb']=1420
        with self.assertRaises(ValueError):
            e.reads(self.first,self.cal,self.clock,stop)
        self.cal[0].insert(0,(0,self.first-1760,339))
        with self.assertRaises(ValueError):
            self.stop()

    def test_late_disable(self):
        stop=self.stop()
        for dt in (3200,3134):
            with self.assertRaises(ValueError):
                e.reads(self.first,self.cal,self.clock,stop|dict(latest=self.first+dt))
        last=stop|dict(latest=self.first+3133)
        self.assertEqual(e.reads(self.first,self.cal,self.clock,last)['byRun'][0],1279)

    def test_b_before_timer(self):
        self.cal[0].insert(0,(0,self.first-1760,339))
        self.assertEqual(self.stop(2800)['timer'],678)
        self.clock['flags'][0]=self.first+709
        self.clock['flags'][1]=self.first+4161
        self.clock['pulse']=self.first+1236
        self.cal[0][:]=[(1,self.first-575,270),(2,self.first+3521,339)]
        self.cal[1].clear()
        result=self.stop(3350)
        self.assertEqual(result['timer'],609)
        self.assertEqual(result['serial'],1307)
        self.assertEqual(result['work'],3111)

    def test_missing_owner(self):
        del self.owner['arm']
        with self.assertRaises(ValueError):
            self.stop()
