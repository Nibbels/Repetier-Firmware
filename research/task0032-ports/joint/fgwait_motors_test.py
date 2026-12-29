"""Wiederhole die sechs Motorpaare mit allen gemeinsamen Timerphasen."""
import unittest

from joint import fgwait_motors as motors
from joint.timer_test import CAPS, COMMON, frontier, model

SPLIT = {
    0xa710:((214,269,274,276,281,283,285),(214,269,274,279,280,295,300),
            (214,269,274,279,281,283,284)),
    0xa70e:((1,215,270,275,280,281,296),(1,215,270,275,280,282,284)),
}


def fixture(tx=84,wait=625):
    base = model()
    keys = {(0xec24,0xa70e),(0xec24,0xa710),(0xec26,0xa70c),(0xec26,0xa70e),
            (0x31464,0xa710),(0x28454,0xa70e)}
    rows = {0xa710:(214,269,274,279,281,295,300),0xa70e:(1,215,270,275,280,282,296),
            0xa70c:(2,3,217,272,277,282,284)}
    old = base[8]|{0x31464:(5,745,751,757,922,1005,1432),
                  0x28454:(740,746,752,917,1000,1427,1433)}
    tails = {0x31464:{1:555},0x28454:{0:550},0xec24:{1:wait+1},0xec26:{0:wait}}
    return ('broad',tx,1,dict.fromkeys(keys,COMMON),rows,{},*base[6:8],old,base[9],tails,*base[11:])


class Motors(unittest.TestCase):
    def test_orders(self):
        for tx,ticks,expected in ((84,625,40966),(84,618,40938),(74,625,40926),(74,618,40898)):
            case = fixture(tx,ticks)
            def run(proof):
                return frontier.summarize(case,SPLIT,verify=True,evaluate=proof.rectangles)[0]
            before = run(motors.timer_retire.Proof(CAPS))
            self.assertEqual(len(before),6)
            self.assertEqual(sum(m.bit_count() for m in before.values()),expected)
            self.assertFalse(run(motors.Proof(CAPS)))

    def test_scan_reserve(self):
        case = fixture()
        for key in ((0xec24,0xa710),(0xec26,0xa70e)):
            for extra,expected in ((2,0),(3,COMMON)):
                mask = 0
                for prices,times,when,slots,a,o in motors.Proof(CAPS).timelines(case,key,SPLIT):
                    if a!=162:
                        continue
                    for b,reg in zip(prices,frontier.cost.geometry(),strict=True):
                        rows = frontier.independent(times,when,b,84,1,reg&COMMON,slots,a+extra,o)
                        for bits in rows.values():
                            mask |= bits
                self.assertEqual(mask,expected)

    def test_scope_and_prefix(self):
        case = fixture()
        proof = motors.Proof(CAPS)
        with self.assertRaises(AssertionError):
            case[4][0xa70c] = (2,4,217,272,277,282,284)
            list(proof.timelines(case,(0xec26,0xa70c),SPLIT))
        other = model()
        for key in other[3]:
            self.assertEqual(list(motors.timer_retire.Proof(CAPS).timelines(other,key,{})),
                             list(proof.timelines(other,key,{})))


if __name__=='__main__':
    unittest.main()
