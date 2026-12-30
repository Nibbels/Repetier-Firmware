from unittest import TestCase

from joint import wait_rxrisespan as p


class RiseSpan(TestCase):
    def setUp(self):
        self.t=18620680
        self.cal=p.fg.cut.grid.calendar(18620563,self.t+15359)
        self.clock=dict(booking=None,priorEnd=18623151,off=18622106,pulse=self.t+15360,
                       wide=[555,557,558,734,791,793],service=dict(compa=900,compb=1218,overflow=1303))

    def test_retirement(self):
        result=p.retiring(self.t,self.cal,self.clock)
        self.assertEqual(result['byRun'],[1165,1423,1562])
        self.assertEqual(result['count'],6)
        self.assertEqual(result['plain']['classes'][145],[0,0,0])

    def test_inclusive(self):
        end=self.t+4*640
        for offset,count in ((-1,6),(0,7)):
            clock=self.clock|dict(off=end+offset-1045,priorEnd=end+offset)
            self.assertEqual(p.retiring(self.t,self.cal,clock)['count'],count)

    def test_reject(self):
        for change in (dict(booking=5480),dict(pulse=self.t+15359),dict(priorEnd=18623150)):
            self.assertRaises(ValueError,p.retiring,self.t,self.cal,self.clock|change)
