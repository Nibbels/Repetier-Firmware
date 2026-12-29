"""Reproduce the two retirement decisions without a linked archive."""
import unittest

from joint import timer_retire as ret
from joint.timer_test import CAPS, COMMON, frontier, model


def fixture():
    base = model()
    fg = {0xf08c:(447,448,449,454,456,458,459),
          0x2b4f8:(451,452,453,458,460,462,463)}
    pc = ret.CALL
    row = {pc:(5,464,470,476,641,724,1151)}
    masks = {(pc,p):COMMON for p in fg}
    return (*base[:3],masks,fg,{},*base[6:8],row,base[9],{pc:{1:286}},{},*base[12:])


class Compare(unittest.TestCase):
    def test_exact_input(self):
        data = fixture()
        prior = dict(open=[317,2446458],timerBounds=dict(byPair=[
            ['0x2ca4e','0xf08c',10196,[[1,1049],[90,1]]],
            ['0x2ca4e','0x2b4f8',10196,[[1,1053],[90,1]]]]))
        result = ret.compare_cases(data,{},prior,CAPS)
        self.assertEqual(result['open'],[315,2426066])
        self.assertTrue(result['oldMasksEqual'])
        prior['timerBounds']['byPair'][0][3][0][1] += 1
        with self.assertRaises(AssertionError):
            ret.compare_cases(data,{},prior,CAPS)
        prior['timerBounds']['byPair'][0][3][0][1] -= 1
        data[3][ret.CALL,0xf08c] &= COMMON-1
        with self.assertRaises(AssertionError):
            ret.compare_cases(data,{},prior,CAPS)

    def test_orders(self):
        data = fixture()
        before = ret.timer_warm.Proof(CAPS)
        now = ret.Proof(CAPS)
        for key in data[3]:
            t = 84+231+286+ret.CLI[key[1]]
            self.assertEqual(before.rectangles(data,key,{},verify=True),{(89,t):COMMON})
            self.assertEqual(now.rectangles(data,key,{},verify=True),{})

    def test_one_more(self):
        data = fixture()
        key = ret.CALL,0x2b4f8
        missed = 0
        for prices,times,when,slots,a,o in ret.Proof(CAPS).timelines(data,key,{}):
            i,t = when
            if i!=1 or times[i]-t!=194:
                continue
            self.assertEqual(84+a+times[i]+33,1279)
            seq = times[:1]+tuple(x+1 for x in times[1:])
            for b,mask in zip(prices,frontier.cost.geometry(),strict=True):
                result = frontier.independent(seq,when,b,84,1,mask & COMMON,slots,a,o)
                missed |= result.get((89,1052),0)
        self.assertEqual(missed,COMMON)

    def test_tariffs(self):
        # Complete joint enumeration of the three upper bounds. The
        # (marked,clear) outcome is also included in the shorter branch.
        original = ret.retire.PENDING
        marked = (162,163,164,182,183,184,185)
        for price,fast in zip(original,marked,strict=True):
            bound = 286+price-8
            self.assertEqual(max(270+price,280+price-2,282+fast),bound)
            self.assertGreater(280+price,bound)
            self.assertGreater(282+price-2,bound)
        data = fixture()
        data[10][ret.CALL][1] = 282
        for key in data[3]:
            self.assertEqual(list(ret.timer_warm.Proof(CAPS).timelines(data,key,{})),
                             list(ret.Proof(CAPS).timelines(data,key,{})))


if __name__=='__main__':
    unittest.main()
