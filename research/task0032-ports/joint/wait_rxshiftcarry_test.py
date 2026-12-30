from unittest import TestCase

from joint import wait_rxshiftcarry as c


class ShiftCarry(TestCase):
    def setUp(self):
        self.row = c.example()
        self.first = self.row['first']
        self.clock = self.row['clock']
        self.calendar = c.grid.calendar(self.first-3092,self.first+15359)

    def test_deadlines(self):
        self.assertEqual(self.row['byRun'],[1275,1713,1797])
        self.assertEqual(self.row['critical'],[13,14])
        self.assertEqual(self.clock['service'],dict(compa=1053,compb=1371,overflow=1456))
        self.assertEqual(self.clock['pulse']-self.first,6595)
        self.assertEqual(self.clock['off']-self.first,9065)

    def test_suffix(self):
        args = self.calendar,c.PAIR,self.clock
        a,b = (self.first+i*640 for i in (13,14))
        self.assertEqual(c.clipped(a,a+1246,*args),1046)
        self.assertEqual(c.step.carried(a,a+1246,*args),1046)
        self.assertEqual(c.clipped(b,b+1246,*args),900)
        self.assertRaises(ValueError,c.step.carried,b,b+1246,*args)
        self.assertRaises(ValueError,c.clipped,b,b+1245,*args)
        self.assertRaises(ValueError,c.clipped,b+57,b+57+1246,*args)
        self.assertRaises(ValueError,c.clipped,a-676,a-676+1246,*args)
        self.assertRaises(ValueError,c.clipped,b,b+1246,(self.calendar[0],[]),c.PAIR,self.clock)
        self.assertRaises(ValueError,c.clipped,b,b+1246,*args[:-1],self.clock|dict(wide=[555]*5))

    def test_earlier_stop(self):
        def read(off):
            clock = self.clock|dict(off=self.first+off,pulse=self.first+off-c.rx.GAP)
            return c.reads(self.first,self.calendar,clock)
        self.assertEqual(read(8927)['byRun'][0],1275)
        self.assertRaises(ValueError,read,8926)
        self.assertRaises(ValueError,c.reads,self.first,self.calendar,self.clock,
                          ((30048,498),(8141,85)))

    def test_pulse_cost(self):
        def change(fee):
            clock = self.clock|dict(inside=[240,242,244,fee,406,408])
            return c.reads(self.first,self.calendar,clock)
        self.assertEqual(change(353)['byRun'][0],1279)
        self.assertRaises(ValueError,change,354)
