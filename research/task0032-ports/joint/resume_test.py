"""Reopen the audited pair rows, preserving their masks and curve order."""
from functools import partial
import unittest
from unittest.mock import patch

from joint import resume as r
from joint import zmove_select_test as selection
from joint import later_again_test as ex
from joint.timer_test import CAPS


def predecessor(case):
    proof = r.e.zpath_split.Proof(CAPS)
    masks,bounds = r.run.front.summarize(case,{},verify=True,
        evaluate=partial(r.e.rx_tail.rectangles,proof))
    return dict(timerBounds=bounds,open=r.run.base.uart.counts(masks))


class Resume(unittest.TestCase):
    def test_select(self):
        for tx in (74,84):
            case = selection.fixture(tx)
            original = predecessor(case)
            self.assertEqual(r.select(case,{},CAPS,original),case)
            self.assertRaises(AssertionError,r.select,case,{},CAPS,original|dict(open=[3,0]))
            rows = original['timerBounds']['byPair']
            rows[-1] = rows[0]
            self.assertRaises(AssertionError,r.select,case,{},CAPS,original)

    def test_same_size_different_clock(self):
        case = ex.example()
        original = predecessor(case)
        row, = original['timerBounds']['byPair']
        original['timerBounds']['byPair'] = [[*row[:3],[[1,1]]]]
        self.assertRaises(AssertionError,r.select,case,{},CAPS,original)

    def test_reject_incomplete(self):
        report = dict(models=[])
        data = {},{},{}
        self.assertRaises(AssertionError,r.project,data,report,1)
        for jobs in (0,-1,13):
            self.assertRaises(ValueError,r.project,data,report,jobs)
        with patch.object(r.cache,'CASES',set()):
            self.assertRaises(ValueError,r.project,data,report,1)


if __name__=='__main__':
    unittest.main()
