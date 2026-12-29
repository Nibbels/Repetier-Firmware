"""Preserve a zero terminal value across ordinary predecessor instructions."""
import unittest
from joint import step_terminal as t


class Terminal(unittest.TestCase):
    def test_predecessors(self):
        rev = {0:{1,2},1:{2},2:{3},3:{4}}
        ins = {p:(2,'ldi','') for p in range(5)}
        self.assertEqual(t.prior(rev,ins,0),[['0x1','0x2','0x3'],['0x2','0x3','0x4']])
        for opcode in ('ret','reti','call','st','sts','out','sei','cli','ijmp'):
            damaged = ins|{4:(2,opcode,'')}
            self.assertRaises(AssertionError,t.prior,rev,damaged,0)
        self.assertRaises(AssertionError,t.prior,rev|{2:set()},ins,0)

    def test_stores(self):
        ins = {p:(4,'lds','r24, 0x0aa2') for p in (0xe608,0xe632)}
        for p,v in t.OWNERS.items():
            ins[p-2] = (2,'ldi',f'r24, 0x{v:02x}')
            ins[p] = (4,'sts','0x0aa2, r24')
        t.anchors(ins)
        for p in t.OWNERS:
            self.assertRaises(AssertionError,t.anchors,ins|{p-2:(2,'ldi','r24, 0x00')})


if __name__=='__main__':
    unittest.main()
