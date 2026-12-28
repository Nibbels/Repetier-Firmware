"""Small independent checks for the WAIT reentry coupling, no archive needed."""
import unittest
from unittest.mock import patch

import solo_auto_reentry as auto


ACTIVE = (172,173,174,239,240,861,862)
PENDING = (204,205,206,224,225,226,227)


def enumerate_costs(row, at, new):
    # Enumerate both outcomes of both new tests for every potentially
    # limiting old length. At deficit >=6 all costs are dominated.
    first = at == 0
    values = []
    for deficit in range(7):
        for saturates in (False,True):
            if saturates and deficit == 0:
                continue
            for second in (False,True):
                if first and row[0] < 13 and (deficit < 5 or new == ACTIVE):
                    continue
                if first and row[0] <= 111 and second and deficit < 3:
                    continue
                values.append(row[at] - deficit - 3*(not saturates) - 2*(not second))
    if values:
        # Keep the older foreground prefix at its unreduced cap.
        return row[:at] + tuple(max(values)+x for x in new[:7-at])


class TestReentry(unittest.TestCase):
    def test_exact_profiles(self):
        for first in range(1,130):
            row = tuple(first+3*i for i in range(7))
            expected = {row}
            for at in range(7):
                for new in (ACTIVE,PENDING):
                    seq = enumerate_costs(row, at, new)
                    if seq is not None:
                        expected.add(seq)
            got = auto.profiles(auto.chain.walks,row,ACTIVE,{},PENDING,13)
            self.assertEqual(set(got),expected)

    def test_reject_other_models(self):
        row = tuple(range(1,8))
        for returns,gap in (({4:742},13),({},0)):
            with self.assertRaises(AssertionError):
                list(auto.profiles(auto.chain.walks,row,ACTIVE,returns,PENDING,gap))
        with self.assertRaises(AssertionError):
            auto.Audit().tails(row,ACTIVE,(),PENDING,13)

    def test_masks_and_z15(self):
        a,b,c = (0xec24,10),(0xec26,11),(0xe7a8,12)
        old = {a:7,b:1,c:4}
        costs = {0xec24:{1:626},0xec26:{0:625}}
        case = ('sample',84,1,old,{}, {}, ACTIVE, (), {}, (), costs, {}, 13,PENDING)
        audit = auto.Audit()
        audit.ready = True
        for z15,bound in ((True,618),(False,625)):
            with patch.object(auto.chain,'check', return_value={a:9}) as call:
                self.assertEqual(audit.refine(case,z15=z15),{a:1,c:4})
                self.assertEqual(call.call_args.args[6],{0xec24:{1:bound+1},0xec26:{0:bound}})
            self.assertEqual(old,{a:7,b:1,c:4})
            self.assertEqual(costs,{0xec24:{1:626},0xec26:{0:625}})
        compact = (*case[:3], {b:1,c:4}, *case[4:10], {0xec26:{0:625}}, *case[11:])
        with patch.object(auto.chain,'check', return_value={}):
            self.assertEqual(audit.refine(compact),{c:4})


if __name__ == '__main__':
    unittest.main()
