from unittest import TestCase

from joint import wait_rxforktrain as tr


class ForkTrain(TestCase):
    def setUp(self):
        self.n=132
        self.t=26347637
        self.end=self.t+131*640+1919
        self.cal=tr.rank.grid.calendar(self.t-1643,self.end)
        self.clock=dict(service=dict(compa=894,compb=1212,overflow=1297),
                        wide=[555,557,558,734,791,793],stop=self.end,
                        inside=[240,242,244,349,406,408],pulse=self.t+25543,off=self.t+25543+2470)
        self.proof=dict(pairs=[[[33328+4*i,270],[8961+i,80]] for i in range(4)],
                        prices=[555,557,558,626,791,793])

    def test_multiple_pairs(self):
        data=tr.reads(self.t,self.n,self.cal,self.clock,self.proof)
        self.assertEqual(data['byRun'],[1238,1485,1569])
        self.assertEqual(data['critical'],[48,49,50,73,74,75,76,99,100,101,102,124,125,126,127])

    def test_missing_last_pair(self):
        self.proof['pairs'].pop()
        self.assertRaises(ValueError,tr.reads,self.t,self.n,self.cal,self.clock,self.proof)

    def test_missing_price(self):
        self.proof['prices'][3]=734
        self.assertRaises(ValueError,tr.reads,self.t,self.n,self.cal,self.clock,self.proof)
        self.clock['inside'][1]=0
        self.assertRaises(ValueError,tr.reads,self.t,self.n,self.cal,self.clock)

    def test_gap_and_end(self):
        self.assertRaises(ValueError,tr.reads,self.t,22,self.cal,self.clock,self.proof)
        self.clock['off']-=1
        self.assertRaises(ValueError,tr.reads,self.t,self.n,self.cal,self.clock,self.proof)

    def test_equality_crosses_boundary(self):
        first=self.t+tr.v.C
        incoming=[[first+i*640,i] for i in range(23)]
        rows=[[t,t,t+82] for t,_ in incoming]
        t=incoming[-1][0]
        rows[21][1:]=[t-33,t+49]
        rows[22][1:]=[t+49,t+131]
        data=dict(received=incoming,reads=[[a,b+33,i] for i,(a,b,_) in enumerate(rows)],
                  rows={'25':rows})
        r=tr.review(data,self.t,23,[640,722,1000],0)
        self.assertEqual(r,dict(peak=640,cross=1,joined=1,byRun=[640,722,0]))
        self.assertRaises(ValueError,tr.review,data,self.t,23,[640,721,1000],0)
        self.assertRaises(ValueError,tr.review,data,self.t,23,[1280,722,1000],0)

    def test_expiry_tie(self):
        cal=([(1,0,270)],[(2,-64,80)])
        service=self.clock['service']
        self.assertEqual(tr.eligible(1212,2000,cal,service),[(1,270),(2,80)])
        self.assertEqual(tr.eligible(1213,2000,cal,service),[(2,80)])
        self.assertFalse(tr.eligible(1234,2000,cal,service))
