"""Both openings of beginSenseOffsetSelection on the old Z wait."""
import unittest

from joint import zmove_select as select
from joint.timer_test import CAPS, COMMON, frontier, model


def fixture(tx=84,wait=625):
    base = model()
    fees = {0x24710:(1,131,133,135,137,139,141),0x24712:(130,132,134,136,138,140,142)}
    old = {0xec24:{1:wait+1},0xec26:{0:wait}}
    return ('broad',tx,1,dict.fromkeys(select.PAIRS,COMMON),fees,*base[5:10],old,*base[11:])


class Selection(unittest.TestCase):
    def test_orders(self):
        for tx in (74,84):
            for wait in (618,625):
                case = fixture(tx,wait)
                def run(proof):
                    return frontier.summarize(case,{},verify=True,evaluate=proof.rectangles)[0]
                self.assertEqual(run(select.zmove_park.Proof(CAPS)),case[3])
                self.assertFalse(run(select.Proof(CAPS)))

    def test_keep_foreground_and_interrupts(self):
        case = fixture()
        for key in select.PAIRS:
            old = select.zmove_park.Proof(CAPS).timelines(case,key,{})
            new = select.Proof(CAPS).timelines(case,key,{})
            for x,y in zip(old,new,strict=True):
                self.assertEqual(x[4],231)
                self.assertEqual(y,(*x[:4],162,x[5]))


if __name__=='__main__':
    unittest.main()
