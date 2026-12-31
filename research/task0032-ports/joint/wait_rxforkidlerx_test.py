from unittest import TestCase

from joint import wait_rxforkidlerx as p


class ForkIdleRx(TestCase):
    def setUp(self):
        self.b,self.o=p.rank.grid.calendar(31146026,p.END)
        self.front=[214,216,218,220,224,226,228]
        self.clock=dict(compb=1305,overflow=1387,wide=[726,728,730,775,777,845])

    def test_paired_adc(self):
        result=p.reads(p.FIRST,154,(self.b,self.o),self.clock,[524,526,528])
        self.assertEqual(result,dict(byRun=[1220,1549,1633],cases=459,
                                     heavyPair=[23,24,25,26]))
        self.assertRaises(ValueError,p.reads,p.FIRST,154,(self.b,self.o),self.clock)

    def test_unequal_grants(self):
        start=p.FIRST+21*640
        self.assertEqual(p.reads(start,3,(self.b,self.o),self.clock,[524,526,528])['cases'],6)
        self.assertRaises(ValueError,p.reads,start,0,(self.b,self.o),self.clock)

    def test_deadline(self):
        pair=([(1,0,495)],[(2,-64,80)])
        self.assertEqual(p.reads(0,1,pair,self.clock,[1,1,587])['byRun'][0],1279)
        self.assertRaises(ValueError,p.reads,0,1,pair,self.clock,[1,1,588])

    def test_first_publication(self):
        def warmup(phase):
            return p.earliest(phase,self.front,self.clock,dict(idlePeriod=3001),self.b,self.o)
        self.assertEqual(warmup(31148403)['margin'],15933)
        self.assertEqual(warmup(31148403)['before'][-1],[31160407,31160711])
        # Do not discard a tie between possible selection and the last byte.
        t=p.FIRST+21*640-(p.s.TX+self.front[0]+6)
        self.assertEqual(warmup(t)['firstPossible'],t)

    def test_calendar(self):
        self.assertRaises(ValueError,p.separate,{},self.front,self.clock,{},self.b[::2],self.o)
        self.assertRaises(ValueError,p.separate,{},self.front,self.clock|dict(compb=5191),
                          {},self.b,self.o)

    def test_old_idle_limit(self):
        paths=dict(idle=dict(full=719,minimum=10,guard=128))
        self.assertRaises(ValueError,p.separate,paths,self.front,self.clock,{},self.b,self.o)
        self.assertRaises(ValueError,p.service,paths,self.front[:5],self.b,self.o)
