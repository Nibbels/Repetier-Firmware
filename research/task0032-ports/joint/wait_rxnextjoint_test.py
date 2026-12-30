from unittest import TestCase

from joint import wait_rxnextjoint as j


class NextJoint(TestCase):
    clock=dict(service=dict(compb=1212,overflow=1297),wide=[555,557,558,734,791,793],
               inside=[240,242,244,349,406,408],pulse=6879391,off=6881861)
    proof=dict(prices=[555,557,558,626,791,793])

    def test_pair(self):
        calendar=j.grid.calendar(6877687,6894400)
        row=j.reads(6879041,calendar,self.clock,self.proof)
        self.assertEqual(row['critical'],[3,4,5,6])
        self.assertEqual(row['byRun'],[1238,1485,1569])
        self.assertRaises(ValueError,j.reads,6879041,calendar,self.clock,None)
        self.assertRaises(ValueError,j.reads,6879041,calendar,self.clock,dict(prices=self.clock['wide']))

    def test_pair_identity(self):
        calendar=j.grid.calendar(6877687,6894400)
        for allowed in (None,(),((28568,270),(7771,85)),((28568,270),(7770,80))):
            self.assertRaises(ValueError,j.reads,6879041,calendar,self.clock,self.proof,allowed)

    def test_changed_previous(self):
        b,o=j.grid.calendar(6877687,6894400)
        b[0]=(28567,6877914,340)
        self.assertRaises(ValueError,j.refine,{},(b,o),[],self.clock)

    def test_late_stop(self):
        calendar=j.grid.calendar(6987121,7003522)
        clock=self.clock|dict(pulse=7001114,off=7003584)
        row=j.reads(6988163,calendar,clock,None)
        self.assertEqual(row['classes'][145],[0,0,0])
        self.assertEqual(row['byRun'],[1025,1283,1422])

    def test_late_pulse(self):
        calendar=j.grid.calendar(7203085,7219466)
        clock=self.clock|dict(pulse=7219526,off=7221996)
        row=j.reads(7204107,calendar,clock,None)
        self.assertEqual(row['classes'][231],[0,0,0])
        self.assertEqual(row['classes'][145],[0,0,0])

    def test_carried(self):
        cal=([(29023,1857,339),(29024,5953,495),(29025,10049,270)],[(7885,5889,80)])
        fees=((29024,495),(7885,80))
        clock=self.clock|dict(service=dict(compb=1368,overflow=1453),pulse=4663,off=7216)
        for t,price in ((6400,1271),(7040,900)):
            self.assertEqual(j.carried(t,t+1246,cal,fees,clock),price)
        for t in (5760,5952,5953+2470-1246):
            self.assertRaises(ValueError,j.carried,t,t+1246,cal,fees,clock)
        self.assertRaises(ValueError,j.carried,6400,7645,cal,fees,clock)
        self.assertRaises(ValueError,j.carried,6400,7646,(cal[0],[(7885,5890,80)]),fees,clock)
        self.assertRaises(ValueError,j.reads,0,cal,clock,self.proof,fees,carry=True)
        self.assertRaises(ValueError,j.reads,0,cal,clock|dict(off=7006),None,fees,carry=True)
        self.assertRaises(ValueError,j.reads,0,cal,clock,None,fees)
        row=j.reads(0,cal,clock,None,fees,carry=True)
        self.assertEqual(row['critical'],[10,11])
        self.assertEqual(row['byRun'],[1272,1710,1794])

    def test_prefix(self):
        for count in (False,0,23,1.5):
            self.assertRaises(ValueError,j.reads,0,([],[]),self.clock,None,count=count)
        self.assertEqual(j.reads(0,([],[]),self.clock,None,count=1)['byRun'],[672,0,0])
        self.assertEqual(j.reads(0,([],[]),self.clock,None,count=2)['byRun'],[672,756,0])
