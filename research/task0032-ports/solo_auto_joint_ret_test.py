"""Direct callers, return targets, and safe use of the NULL bound."""
import unittest
from unittest.mock import patch

import solo_auto_joint_ret as ret


def graph():
    code = bytearray(ret.RET+2)
    code[ret.RET:] = bytes.fromhex('0895')
    edges = {ret.RET:set()}
    calls = {}
    for p,s in ((0x91de,'0fb7f894'),(0x97b8,'c82e73cd'),(0x9c3e,'c82e80912404')):
        code[p:p+len(s)//2] = bytes.fromhex(s)
        calls[p-4] = 0x2073e
        edges[p-4],edges[p] = {p},{p+2}
    return code,edges,{0x2073e:set(calls)},calls


class JointReturn(unittest.TestCase):
    def test_external_edge(self):
        args = graph()
        self.assertEqual(ret.check(*args),ret.RET)
        args[2][0x20748] = {0x1234}
        with self.assertRaises(AssertionError):
            ret.check(*args)

    def test_reject_other_caller(self):
        for p in (0x91de,0x91e0,0x97ba,0x9c40,ret.RET):
            args = graph()
            args[0][p] ^= 1
            with self.assertRaises(AssertionError):
                ret.check(*args)

    def test_null_only_with_checked_sites(self):
        p,q,r = (0xec26,ret.RET),(0xe802,ret.RET),(0xe7a8,ret.RET)
        table={ret.CLI:(286,),ret.RET:(5,6,347,348,350,352,365)}
        case=('broad',84,1,{p:3,q:7,r:2},table,{ret.CLI:(151,)},(),((),{}),{},(),{},{},13,())
        with patch.object(ret.chain,'check',side_effect=[{p:5},{}]) as checker:
            self.assertEqual(ret.refine(ret.RET,case),{p:1,r:2})
            for a,x,key in zip(checker.call_args_list,(157,292),(p,q),strict=True):
                self.assertEqual(set(a.args[0]),{key})
                self.assertEqual(a.args[3][ret.RET],(5,6,x,348,350,352,365))
        self.assertEqual(table[ret.RET][2],347)


if __name__=='__main__':
    unittest.main()
