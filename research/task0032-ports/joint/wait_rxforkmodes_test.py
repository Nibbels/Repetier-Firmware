from unittest import TestCase
from joint import wait_rxforkmodes as p


class Modes(TestCase):
    def test_credit(self):
        self.assertEqual(p.credit(1352,147,2,1,False),(3,'advance',[231,145]))
        self.assertEqual(p.credit(1912,152,4,1,True),(4,'base',[231,145]))
        self.assertEqual(p.credit(1656,147,5,1,False),(4,'deferred',[]))
        self.assertEqual(p.credit(5405,147,13,1,True),(13,'base',[231,145]))
        self.assertEqual(p.credit(676,147,0,-1,True),(1,'turn',[180,231,231,145]))
        self.assertEqual(p.credit(0,147,2,-1,False),(0,'reverse',[231,231,145]))
        self.assertRaises(ValueError,p.credit,6080,147,0,-1,False)
        self.assertRaises(ValueError,p.credit,675,146,0,1,True)

    def test_grid(self):
        d=p.m.D
        self.assertEqual(p.arm(6080**2,6080,5405**2,19),6080**2)
        self.assertEqual(p.arm(6080**2,6080,5405**2,18),5405**2+16*d)
        self.assertEqual(p.arm(4*d,2533,0,28),5*d)
        self.assertEqual(p.arm(d,6080,0,2),0)
        self.assertRaises(ValueError,p.arm,4*d,6080,0,2)
        self.assertRaises(ValueError,p.arm,d,6080,0,1)

    def test_prefix(self):
        c=p.v.C
        report=dict(at=20,through=4000,chain=[231,145],steps=[dict(earliest=500)])
        data=dict(rows={'21':[[c+1000,c+1001,c+1232]],'17':[[c+500,c+502,c+1002]]})
        self.assertEqual(p.observe(data,report)['compa'],[[1000,1001,231]])
        self.assertRaises(ValueError,p.observe,data,report|dict(chain=[145]))
        self.assertRaises(ValueError,p.observe,data,report|dict(steps=[dict(earliest=501)]))
