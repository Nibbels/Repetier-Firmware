import json
from unittest import TestCase

from joint import wait_rxcruisefg as fg


class CruiseForeground(TestCase):
    def setUp(self):
        self.row = dict(at=fg.BEGIN+90000,feature=0,high=128,unused=0,current=190,target=210,samples=0)

    def test_calendar(self):
        self.assertEqual(fg.schedule(self.row),dict(begin=1975002,end=2777817,
                         throughFeature=3576537))
        for at in (fg.BEGIN-1,fg.END+1,fg.END*1.0,True):
            self.assertRaises(ValueError,fg.schedule,self.row|dict(at=at))

    def test_pressure(self):
        for count in (-1,1,2,3,255,0.0,False):
            self.assertRaises(ValueError,fg.schedule,self.row|dict(samples=count))
        self.assertEqual(fg.HEALTHY,(13,15,16,18,20,22,24))

    def test_conditions(self):
        for key in ('feature','high','unused','current','target'):
            self.assertRaises(ValueError,fg.schedule,self.row|{key:self.row[key]+1})
        self.assertRaises(ValueError,fg.schedule,self.row|dict(current=208))
        self.assertRaises(ValueError,fg.schedule,self.row|dict(feature=False))

    def test_prices(self):
        self.assertEqual(fg.OPEN[:3],(392,394,396))
        self.assertEqual(fg.UNBOUND[:3],(219,221,223))
        self.assertEqual(fg.CURVE,(170,171,173,175,177,179,203))
        self.assertLessEqual(fg.CURVE[2]+6,186)

    def test_bad_evidence(self):
        old = dict(self.row,at=455030,samples=1,memory=fg.rev.cut.PIN)
        prior = ('WAIT_RXREVOKECUT '+json.dumps(old,sort_keys=True)+'\n').encode()
        self.assertEqual(fg.rev.window(prior)[0],old)
        self.assertRaises(ValueError,fg.window,prior[:-1],b'')
        self.assertRaises(ValueError,fg.window,prior,b'WAIT_RXCRUISECUT {}\n')
        self.assertRaises(ValueError,fg.window,prior,prior)

    def test_transition_indices(self):
        self.assertEqual(fg.BEGIN,fg.nxt.END+1)
        self.assertEqual(fg.END+1-fg.BEGIN,196*4096)
        self.assertEqual(fg.schedule(self.row)['throughFeature']-fg.END,195*4096)
        self.assertEqual(fg.first.stop.bound(196,194),390)
        self.assertRaises(ValueError,fg.first.stop.bound,196,195)
