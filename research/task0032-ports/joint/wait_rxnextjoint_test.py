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
