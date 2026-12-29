"""Both tool clock entries, initially restoring all 10,196 common phases."""
import unittest

from joint import zmove
from joint.timer_test import CAPS, COMMON, frontier, model

SPLIT = {0xa95a:((205,206,207,208,209,211,213),(205,206,207,208,210,211,212))}


def fixture(tx=84,wait=625):
    base = model()
    rows = {0xa958:(1,159,160,161,162,164,165),0xa95a:(158,159,160,161,163,164,166)}
    tails = {0xec24:{1:wait+1},0xec26:{0:wait}}
    return ('broad',tx,1,dict.fromkeys(zmove.PAIRS,COMMON),rows,*base[5:10],tails,*base[11:])


class ToolClock(unittest.TestCase):
    def test_orders(self):
        for tx in (74,84):
            for wait in (618,625):
                case = fixture(tx,wait)
                def run(proof):
                    return frontier.summarize(case,SPLIT,verify=True,evaluate=proof.rectangles)[0]
                self.assertEqual(run(zmove.zpath_split.Proof(CAPS)),case[3])
                self.assertFalse(run(zmove.Proof(CAPS)))

    def test_first_byte(self):
        case = fixture()
        for key in zmove.PAIRS:
            for charge,expected in ((179,0),(180,COMMON)):
                mask = 0
                for prices,times,when,slots,a,o in zmove.Proof(CAPS).timelines(case,key,SPLIT):
                    self.assertEqual(a,162)
                    for b,reg in zip(prices,frontier.cost.geometry(),strict=True):
                        args = times,when,b,84,1,reg&COMMON,slots,charge,o
                        actual,brute = frontier.failures(*args),frontier.independent(*args)
                        self.assertTrue(frontier.dominates(actual,brute))
                        self.assertTrue(frontier.dominates(brute,actual))
                        for bits in brute.values():
                            mask |= bits
                self.assertEqual(mask,expected)

    def test_other_sites(self):
        case = model()
        for key in case[3]:
            previous = zmove.zpath_split.Proof(CAPS)
            self.assertEqual(list(previous.timelines(case,key,{})),
                             list(zmove.Proof(CAPS).timelines(case,key,{})))


if __name__=='__main__':
    unittest.main()
