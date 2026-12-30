from unittest import TestCase

from joint import wait_rxmorespan as m


class MoreSpan(TestCase):
    plain=dict(old=[177,234,236,349,406,408],fresh=[170,171,172,349,406,408],
               ret=[215,217,218,219,220,221],minimum=235,afterProbe=115,anchor=[572,626])
    curve=[170,171,173,175,177,179,203]
    clock=dict(wide=[555,557,558,734,791,793],service=dict(compa=1050))

    def sample(self,n,changes=None,plain=None):
        first=m.grid.TIMES[n-91]
        count,k,end,t,b,o,due=m.empty.POINT[n]
        point=dict(packet=n,at=first+end+1,count=count,step=k,nextT=first+t,
                   nextB=first+b,nextO=first+o,nextA=first+due if due else None)
        return m.right(point|(changes or {}),plain or self.plain,self.curve,self.clock,
                       first,first+13440)

    def test_pending_stop(self):
        after=self.sample(102)
        self.assertEqual(after['byRun'],[1250,1710,1794])
        self.assertEqual(after['prices'],[293]*2+[1250]*14)
        self.assertEqual((after['endOff'],after['second']),(6073,7418))

    def test_adc(self):
        after=self.sample(106)
        self.assertEqual(after['byRun'],[1143,1571,1710])
        self.assertEqual((after['doneB'],after['doneO']),(10060,10082))
        self.assertEqual((after['latest'],after['second']),(9600,11430))
        self.assertLess(after['latest']+1246,after['second'])
        self.assertGreater(10240+1246,after['second'])

    def test_wrong_state(self):
        for n in (102,106):
            for key in ('at','nextA','nextB','nextO','nextT','count','step'):
                self.assertRaises(ValueError,self.sample,n,{key:0})
            self.assertRaises(ValueError,self.sample,n,{},self.plain|dict(anchor=[571,626]))
