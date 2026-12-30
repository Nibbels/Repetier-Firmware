from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxjoinrx as j


FRONT = [170,171,173,175,177,179,203]
PATH = dict(minimum=249,old=[177,234,236,349,406,408],
            fresh=[170,171,172,349,406,408],ret=[215,217,218,219,220,221])
PRICES = [385,387,388,519,576,578]


class JoinRx(TestCase):
    def test_old_or_fresh(self):
        self.assertEqual(j.costs(dict(reuse=PATH),FRONT),PRICES)
        wide = j.costs([PATH],FRONT,True)
        self.assertEqual(wide,[555,557,558,734,791,793])
        self.assertRaises(ValueError,j.reads,wide,339,350)
        self.assertEqual(j.charge(5,FRONT,None,None),179)
        self.assertEqual(j.charge(5,FRONT,PATH,None),408)
        self.assertEqual(j.charge(5,FRONT,None,PATH),578)

    def test_budget(self):
        self.assertEqual(j.reads(PRICES,339,350),[1217,1356,1440])
        self.assertEqual(j.reads(PRICES,339,412)[0],1279)
        self.assertRaises(ValueError,j.reads,PRICES,339,413)
        self.assertRaises(ValueError,j.reads,PRICES,495,575)
        self.assertRaises(ValueError,j.reads,PRICES[:5],339,350)
        with patch.object(j,'GAP',2117):
            self.assertRaises(ValueError,j.reads,PRICES,339,350)

    def test_packets(self):
        rows = [j.packet(t,4618865,PRICES) for t in j.FIRST]
        self.assertEqual([x['pair'][0] for x in rows],[27964,27980,27996,28012])
        self.assertEqual(rows[0]['last']+j.hot.selection(),4424025)
        self.assertEqual(rows[-1]['last']+j.p.TAIL,4613448)
        self.assertRaises(ValueError,j.packet,j.FIRST[-1],4613448,PRICES)
        # Shift N58 to place B27968 exactly on the final selection deadline.
        self.assertRaises(ValueError,j.packet,j.FIRST[0]+385,4618865,PRICES)

    def test_inputs(self):
        self.assertRaises(ValueError,j.charge,5,FRONT,PATH,PATH|dict(minimum=5))
        self.assertRaises(ValueError,j.charge,5,FRONT,PATH|dict(old=[1]*5),None)
        for k in (-1,True,5.0,6):
            self.assertRaises(ValueError,j.charge,k,FRONT,None,PATH)
        for name,pin in j.PINS.items():
            self.assertRaises(ValueError,j.s.load,name,b'{}\n',pin)
