"""Combine independent stop, split-wait and fourth-opening cases."""
import unittest
from unittest.mock import patch

from joint import extend as e
from joint import fgwait_stop_test as braking
from joint import zpath_four_test as fourth
from joint import zpath_split_test as split
from joint.timer_test import CAPS


def fixture(tx):
    cases = braking.fixture(tx),fourth.fixture(tx),split.fixture(tx)
    result = list(cases[0])
    for i in (3,4,5,8,10,11):
        result[i] = {}
        for case in cases:
            for k,v in case[i].items():
                assert result[i].setdefault(k,v)==v
    return tuple(result)


class Extension(unittest.TestCase):
    def test_partition(self):
        for tx in (74,84):
            case = fixture(tx)
            initial = e.run.front.summarize(case,{},verify=True,
                evaluate=e.pending.timer_retire.Proof(CAPS).rectangles)[0]
            self.assertEqual(len(initial),8)
            start = e.run.base.audit.replace(case,initial)
            masks,r = e.qualify(start,{},CAPS,None)
            self.assertEqual(masks,{})
            self.assertEqual(r['open'],[0,0])
            self.assertEqual(r['priorOpen'],[8,1000+232+76+66 if tx==84 else 880+112+50+19])
            def pairs(k):
                return {(int(a,16),int(b,16)) for a,b in r['closed'][k]}
            self.assertEqual(pairs('timer'),e.zpath_four.PAIRS)
            self.assertEqual(pairs('stop'),e.fgwait_stop.PAIRS)
            self.assertEqual(pairs('rxTail'),set(e.zpath_split.PAIRS))

    def test_incomplete(self):
        # Three stop pairs may only be dropped together if no phase survives.
        with patch.object(e.fgwait_stop,'REJECT',tuple(range(426,440,2))):
            with self.assertRaises(AssertionError):
                e.qualify(fixture(84),{},CAPS,None)
        self.assertRaises(AssertionError,e.run.fewer,{1:5},{1:3})


if __name__=='__main__':
    unittest.main()
