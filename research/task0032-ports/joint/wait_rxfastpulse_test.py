from unittest import TestCase

from joint import wait_rxfastpulse as f


CURVE = [170,171,173,175,177,179,203]
PATH = dict(minimum=368,fresh=[170,171,172,349,406,408],read=[527,581])
COMMON = dict(irq=0,pending=0,fifo=0,enabled=1,skip=False)
BASE = dict(**COMMON,packet=71,at=5882588,firstByte=5883644,nextT=5882604,
            nextB=5882586,nextO=5882522,nextA=None,flags=7,mask=517)
ADVANCE = dict(**COMMON,packet=72,at=6011509,firstByte=6013700,nextT=6012298,
               nextB=6013658,nextO=6013594,nextA=6012058,flags=0,mask=519,
               compa=[[6009498,6009500,6009731]])


class FastPulse(TestCase):
    def test_pending_pair(self):
        def end(cut,q=PATH):
            return f.clear(cut,[q],CURVE,350)
        self.assertEqual(end(BASE),5883285)
        self.assertEqual(end(BASE|dict(firstByte=5883286)),5883285)
        for edit in (dict(firstByte=5883285),dict(flags=4),dict(irq=1),dict(nextB=5882587)):
            self.assertRaises(ValueError,end,BASE|edit)
        self.assertRaises(ValueError,end,BASE,PATH|dict(read=[171,581]))

    def test_armed_stop(self):
        def end(**edit):
            return f.clear(ADVANCE|edit,[PATH],CURVE,350)
        self.assertEqual(end(),6012627)
        self.assertEqual(end(nextO=6012628),6012627)
        for edit in (dict(nextO=6012627),dict(nextA=6011969),dict(mask=517),
                     dict(pending=1),dict(flags=2),dict(fifo=1)):
            self.assertRaises(ValueError,end,**edit)

    def test_reads(self):
        prices = [555,557,558,734,791,793]
        for inside in ([240,242,244,349,406,408],[177,234,236,349,406,408]):
            self.assertEqual(f.reads(prices,inside,339,350),[1159,1417,1556])
            self.assertEqual(f.reads(prices,inside,459,459)[0],1279)
            self.assertRaises(ValueError,f.reads,prices,inside,460,460)
            self.assertRaises(ValueError,f.reads,prices,inside,339,583)
            self.assertRaises(ValueError,f.reads,prices[::-1],inside,339,350)

    def test_short_top(self):
        prices = [555,557,558,734,791,793]
        lead = dict(PATH,minimum=367,read=[916,970],arm=[924,978],minAfterRead=546,
                    old=[177,234,236,349,406,408],ret=[215,217,218,219,220,221])
        self.assertRaises(ValueError,f.p.interior,lead)
        self.assertEqual(f.reads(prices,None,339,350),[1245,1503,1642])
        self.assertEqual(f.reads(prices,None,373,373)[0],1279)
        self.assertRaises(ValueError,f.reads,prices,None,374,374)

    def test_reports(self):
        for key,pin in f.PINS.items():
            self.assertRaises(ValueError,f.s.load,key,b'{}\n',pin)
