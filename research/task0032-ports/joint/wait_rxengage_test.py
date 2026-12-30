from unittest import TestCase

from joint import wait_rxengage as e


class Engage(TestCase):
    def setUp(self):
        self.timer = dict(lag=896,wall=3420,interval=[2001,4477])
        self.window = dict(overflow=1043)
        self.armed = dict(head=163,millis=546,full=4193,top=47338,period=47339)

    def test_range(self):
        row = e.times(self.timer,self.window,self.armed)
        self.assertEqual(row['flag'],[897470,907307])
        self.assertEqual(row['firstX'],[944809,954646])
        self.assertEqual(row['returned'],917536)
        self.assertLess(row['flag'][0],901786)
        self.assertGreater(row['flag'][1],901786)

    def test_clamp(self):
        for change in (dict(period=47338),dict(head=1105),dict(top=10357,period=10358)):
            self.assertRaises(AssertionError,e.times,self.timer,self.window,self.armed|change)
        self.assertRaises(ValueError,e.times,self.timer,self.window,self.armed|dict(full=4194))

    def test_pointer(self):
        a = dict(fresh=[170,171,172],ret=[141,143,148],old=[170,171,172],minimum=59)
        z = a|dict(ret=[215,217,218],old=[194,199,200],minimum=624)
        actual = [e.fees(i,a,z,e.active.CURVES['queued']) for i in range(3)]
        self.assertEqual(actual,[607,609,717])
        self.assertGreater(actual[2],e.fees(2,a,z,e.s.fg.QUEUED))
        self.assertRaises(ValueError,e.geometry,b'')
