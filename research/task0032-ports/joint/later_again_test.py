"""Reproduce the critical WAIT pair independently of the checkpoint."""
import unittest
from unittest.mock import patch

from joint import later_again as s

P = 0xe438
KEY = s.WAIT,P
COMMON = s.pending.run.front.chain.COMMON
SAMPLE = ['0xec26','0xe438',COMMON.bit_count()]
ROW = [SAMPLE+[[]]]


def example(tx=84):
    return ('recent',tx,1,{KEY:COMMON},{P:(520,522,524,526,528,530,532)},{},
            (172,173,174,239,240,861,862),((172,173,174,375,1188,1199,1201),{4:742,5:744}),
            {s.WAIT:(827,833,839,1004,1087,1514,1520)},(739,850,808,808),
            {s.WAIT:{0:625}},{s.WAIT:(230,232,234,236,239,241,243)},13,
            (204,205,206,224,225,226,227))


def peer(tx=84):
    return dict(model=['recent',tx,1],sites={'0xec26':dict(earliestA={s.PROFILE:1641})})


class Again(unittest.TestCase):
    def test_strict_selection(self):
        for tx in (74,84):
            final = tx+625+524+2*82
            x = s.margin(example(tx),KEY,final+1)
            self.assertEqual(x,dict(rx=3,fromTx=final+1,fromReti=689,longSample=806,shortSample=785))
            with self.assertRaises(AssertionError):
                s.margin(example(tx),KEY,final)

    def test_independent_prices(self):
        for tx in (74,84):
            case = example(tx)
            x = s.qualify(case,{},None,peer(tx),ROW)
            self.assertEqual(x['noClock'],[SAMPLE])
            for name in ('noClockNoPauseStablePins','settled','normal'):
                self.assertEqual(x[name],[])
            self.assertEqual(case,example(tx))

    def test_reject_raised_envelope(self):
        with patch.dict(s.SETTLED,{s.WAIT:450}):
            x = s.qualify(example(),{},None,peer(),ROW,check_margins=False)
        self.assertEqual(x['settled'],[SAMPLE])
        self.assertEqual(x['margins'],[])

    def test_only_selected_model(self):
        wrong = peer(74)
        with self.assertRaises(AssertionError):
            s.qualify(example(),{},None,wrong,ROW)
        self.assertIsNone(s.qualify(('recent',84,2),{},None,None,ROW))

    def test_no_shared_timer_discount(self):
        c = example()
        c[10][s.WAIT][1] = 100
        with self.assertRaises(AssertionError):
            s.qualify(c,{},None,peer(),ROW,check_margins=False)

    def test_phase_premise(self):
        c = example()
        c[3][KEY] |= s.pending.run.front.chain.phase.visible(2,1531)
        with self.assertRaises(AssertionError):
            s.margin(c,KEY,1641)


if __name__=='__main__':
    unittest.main()
