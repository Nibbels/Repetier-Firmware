from unittest import TestCase

from joint import wait_rxtailspan as p


class TailSpan(TestCase):
    def setUp(self):
        self.first=p.grid.TIMES[155-139]
        self.calendar=p.grid.calendar(self.first-406,self.first+15359)
        self.clock=dict(booking=4428,pulse=self.first+9743,off=self.first+12213,
                        wide=[555,557,558,734,791,793],inside=[240,242,244,349,406,408],
                        service=dict(compa=1053,compb=1371,overflow=1456))

    def test_select_before_pair(self):
        result=p.late_pair(self.first,self.calendar,self.clock)
        self.assertEqual(result['byRun'],[1159,1713,1797])
        self.assertEqual(result['select'],786)

    def test_pair_and_booking(self):
        self.assertRaises(ValueError,p.late_pair,self.first,self.calendar,self.clock|dict(booking=4429))
        self.calendar[1][0]=(8237,self.first+14466,80)
        self.assertRaises(ValueError,p.late_pair,self.first,self.calendar,self.clock)

    def test_previous_b(self):
        self.clock['service']['compb']=13440-10435
        self.assertRaises(ValueError,p.late_pair,self.first,self.calendar,self.clock)
