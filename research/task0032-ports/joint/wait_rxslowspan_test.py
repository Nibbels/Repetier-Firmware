from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxslowspan as p


class SlowSpan(TestCase):
    def setUp(self):
        self.front=list(p.tail.FRONT)+[203]
        plain=dict(minimum=235,ret=[215,217,218,219,220,221],afterProbe=115,shortRet=107,
                   fresh=[170,171,172,349,406,408],old=[177,234,236,349,406,408])
        base=plain|dict(minimum=240,read=[527,581],arm=[553,607],afterOpen=833,full=1528,
                        firstOpen=[633,695],minAfterRead=900,old=[240,242,244,349,406,408])
        self.paths=dict(round=plain,roundJoin=plain,keepOld=base,keepNew=base)
        self.clock=dict(booking=3689,wide=[555,557,558,734,791,793],
                        service=dict(compa=894,compb=1212,overflow=1297))

    def trial(self,n,at,clock,edit=None):
        cal=p.grid.calendar(at,p.grid.TIMES[n-123]+15359)
        if edit:
            edit(cal)
        return p.triple(dict(packet=n,at=at),self.paths,cal,self.front,clock)

    def test_pairs(self):
        proof,pair=self.trial(124,11689404,self.clock)
        self.assertEqual(proof['first'],1238)
        self.assertEqual(pair,((29744,270),(8065,80)))
        proof,pair=self.trial(130,12240864,self.clock|dict(booking=3842))
        self.assertEqual(pair,((29880,270),(8099,80)))

    def test_wrong_predecessor(self):
        def remove(cal):
            cal[0][:]=[r for r in cal[0] if r[0]!=29743]
        self.assertRaises(ValueError,self.trial,124,11689404,self.clock,remove)

    def test_join_after_booking(self):
        with patch.object(p.x,'trajectory',return_value=dict(base=[3689],joins=[3690])):
            self.assertRaises(ValueError,self.trial,124,11689404,self.clock)

    def test_changed_price(self):
        def change(cal):
            i,t,_=cal[0][2]
            cal[0][2]=(i,t,276)
        self.assertRaises(ValueError,self.trial,124,11689404,self.clock,change)

    def test_unbound_service(self):
        self.assertRaises(ValueError,self.trial,124,11689404,self.clock|dict(service={}))
