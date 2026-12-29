"""One marked X44 transmission, its lifetime and both receiver order checks."""
from functools import partial
from unittest.mock import patch
import unittest

from joint import zmove_wait as wait
from joint.timer_test import CAPS, COMMON, model


def sample():
    case = model()
    fees = {0x24786:(1,112,117,119,124,126,130),
            0x24788:(111,116,118,123,125,129,203)}
    split = {0x24786:((1,112,117,118,120,125,130),(1,112,117,119,124,126,128)),
             0x24788:((111,116,117,119,124,125,203),(111,116,117,119,124,129,131),
                      (111,116,118,123,125,127,129))}
    keys = ((0xec24,0x24788),(0xec26,0x24786),wait.KEY)
    return (*case[:3],dict.fromkeys(keys,COMMON),fees,*case[5:]),split


class Marker(unittest.TestCase):
    def test_domain_and_rollover(self):
        self.assertEqual(wait.ring(),{61:4160,74:43680,78:85344,84:2016})
        for tail in range(64):
            head,mark = (tail+6)&63,(tail+2)&63
            self.assertEqual([wait.selected(head,tail,mark,n) for n in range(7)],
                             [78,84,74,74,74,74,61])
            self.assertEqual(wait.selected(head,tail,None),74)
            self.assertEqual(wait.selected(head,tail,tail),78)
            self.assertEqual(wait.selected(head,tail,(tail+7)&63),78)
            self.assertEqual(wait.selected(head,tail,(tail+1)&63),84)
            self.assertEqual(wait.selected(tail,tail,(tail+1)&63),61)
        for args in ((64,0,None),(0,-1,None),(0,0,64),(1,0,None,-1),(1,0,None,2)):
            self.assertRaises(ValueError,wait.selected,*args)

    def test_cost_coupling(self):
        times = (736,940,941,942,960,961,962)
        when = 1,741
        adjusted = wait.adjust(wait.KEY,times,when)
        self.assertEqual(adjusted,(736,936,937,938,956,957,958))
        self.assertEqual(78+231+times[1]+33,1282)
        self.assertEqual(78+231+adjusted[1]+33,1278)
        self.assertEqual(84+231+adjusted[1]+33,1284)
        self.assertIs(wait.adjust((0xec24,0x24788),times,when),times)
        self.assertIs(wait.adjust(wait.KEY,times,(0,537)),times)
        self.assertIs(wait.adjust(wait.KEY,times,(1,771)),times)
        self.assertRaises(AssertionError,wait.adjust,wait.KEY,(*times[:-1],963),when)

    def test_orders(self):
        case,split = sample()
        clock = wait.pwmprice.Proof(wait.zmove_select.Proof(CAPS))
        def solve(rule):
            return wait.f.summarize(case,split,verify=True,evaluate=partial(rule,clock))[0]
        self.assertEqual(solve(wait.rx_tail.rectangles),case[3])
        with patch.object(wait,'adjust',lambda key,t,w:t):
            self.assertEqual(solve(wait.rectangles),{wait.KEY:COMMON})
        original = dict(case[3])
        result = wait.qualify(case,split,CAPS,case[3])
        self.assertEqual(result['open'],[0,0])
        self.assertEqual(len(result['closed']),3)
        self.assertTrue(result['conditional'])
        self.assertFalse(result['releaseProof'])
        self.assertEqual(case[3],original)
        self.assertRaises(ValueError,wait.qualify,(case[0],74,*case[2:]),split,CAPS,case[3])


if __name__=='__main__':
    unittest.main()
