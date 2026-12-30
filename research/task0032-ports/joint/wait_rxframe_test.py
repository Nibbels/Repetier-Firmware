import unittest
from unittest.mock import patch

from joint import wait_rxframe as frame


class Frame(unittest.TestCase):
    def setUp(self):
        self.ret = {'idle':[592,593],'retire':[552,557],'retry':[294,295],'resume':[497,498]}
        self.times = frame.timing(*frame.origin.windows(12,0))

    def test_deadline(self):
        self.assertEqual(self.times,dict(earlyRetire=38734,resume=35185,nominal=36000))
        for level,skip in ((12,1),(12,4),(13,0),(15,7)):
            self.assertRaises(ValueError,frame.timing,*frame.origin.windows(level,skip))
        for lo,hi in ((34834,34866),(34866,34835),(34835,34867),(34835.0,34866)):
            self.assertRaises(ValueError,frame.timing,lo,hi)

    def test_frame(self):
        sample = frame.ages(368,self.ret,self.times)
        self.assertEqual(sample['old'],dict(idle=1276,retire=1239,retry=1181,resume=1181))
        self.assertEqual((sample['direct'],sample['guarded']),(39573,40865))
        self.assertRaises(ValueError,frame.ages,381,self.ret,self.times)
        self.ret['idle'] = [601,602]
        self.assertRaises(AssertionError,frame.ages,368,self.ret,self.times)

    def test_boundary(self):
        last = frame.FIRST+frame.t.LIMIT
        bound = frame.ages(368,self.ret,self.times)['guarded']
        self.times['resume'] += last-bound
        self.assertEqual(frame.ages(368,self.ret,self.times)['guarded'],last)
        self.times['resume'] += 1
        self.assertRaises(AssertionError,frame.ages,368,self.ret,self.times)

    def test_position(self):
        with patch.object(frame,'FIRST',39040):
            self.assertRaises(AssertionError,frame.calendar)
        with patch.object(frame,'FG',(209,211)):
            self.assertRaises(AssertionError,frame.timing,34835,34866)
