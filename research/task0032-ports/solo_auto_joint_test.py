"""Unit tests for combined caller and Timer1 bounds. No archive required."""
import unittest
from unittest.mock import patch

import solo_auto_joint as joint


SHORT = (172,173,174,239,240,861,862)
FRESH = ((172,173,174,375,1188,1199,1201),{4:742,5:744})
PENDING = (204,205,206,224,225,226,227)
LEFT,RIGHT,OTHER = (0x31464,0x15686),(0xe7f6,0x29b16),(0x31464,0xe40c)


def example():
    return ('broad',84,1,{LEFT:7,RIGHT:9,OTHER:11},
            {LEFT[1]:(171,173,174,178,180,182,184),RIGHT[1]:(173,175,180,185,187,188,190)},
            {},SHORT,FRESH,{},(),{0x31464:{1:555},0xe7f6:{0:505}}, {},13,PENDING)


class Joint(unittest.TestCase):
    def test_only_first_admission(self):
        case = example()
        walks = joint.chain.walks
        with patch.object(joint.chain,'check',side_effect=[{LEFT:8},{RIGHT:3}]) as check:
            self.assertEqual(joint.refine(joint.TIGHT,case),{RIGHT:1,OTHER:11})
            self.assertEqual(case,example())
            for call,key in zip(check.call_args_list,(LEFT,RIGHT),strict=True):
                args = call.args
                self.assertEqual(set(args[0]),{key})
                self.assertEqual(args[3],{key[1]:(joint.TIGHT[key[1]],)+case[4][key[1]][1:]})
                self.assertEqual(args[4:6],(SHORT,{}) if key==LEFT else FRESH)
        self.assertIs(joint.chain.walks,walks)

    def test_no_double_count(self):
        row = (171,175,180,185,187,188,190)
        args = row,*FRESH,PENDING,13
        original = list(joint.chain.walks(*args))
        refined = list(joint.clock.profiles(joint.chain.walks,*args,kind='zero'))
        self.assertEqual(len(original),len(refined))
        self.assertTrue(any(x!=y for x,y in zip(original,refined)))
        for a,b in zip(original,refined,strict=True):
            cut = 2 if a[0]==row[0]+172 else 0
            self.assertEqual(b,tuple(t-cut for t in a))

    def test_reject_changed_bounds(self):
        case = example()
        case[4][LEFT[1]] = (170,)*7
        with self.assertRaises(AssertionError):
            joint.refine(joint.TIGHT,case)
        case = example()
        case[10][LEFT[0]] = {1:554}
        with self.assertRaises(AssertionError):
            joint.refine(joint.TIGHT,case)
        with self.assertRaises(AssertionError):
            joint.refine({0x29b16:170},example())


if __name__=='__main__':
    unittest.main()
