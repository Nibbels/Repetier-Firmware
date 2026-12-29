"""Boundary and differential checks for the two X44 WAIT sites."""
import unittest
from joint import zpath
from joint.timer_test import CAPS, COMMON, frontier, model


def fixture():
    before=model()
    table={0xe432:(1,2,539,541,542,543,548),0x1f412:before[4][0x1f412],
           0x11688:(1,455,456,457,462,464,466),0x277e4:(5,7,9,13,16,19,21)}
    keys={(pc,p):COMMON for pc in zpath.WAIT for p in table}
    return (*before[:3],keys,table,*before[5:])


class TestWait(unittest.TestCase):
    def test_deadline(self):
        for first in range(61001):
            for last in (first,min(first+205,61000)):
                self.assertEqual(max(min(first+1,3000),last+128),last+128)
        # A natural wrap breaks the implication, even with zero remainder.
        first,last=65535,0
        self.assertNotEqual(max(min(first+1,3000),last+128),last+128)
        self.assertEqual(128-113+4,19)

    def test_base(self):
        for period in (0,1,3000,65535):
            for difference in (1,65536,0x7fffffff):
                raw=(period-difference)&0xffffffff
                signed=raw-(1<<32) if raw>=1<<31 else raw
                self.assertEqual(signed,period-difference)
                self.assertLess(signed+65536,0x1000000)
        # Without the sign test a saturating addition is possible.
        self.assertGreaterEqual(0xffffff-1+65536,0x1000000)

    def test_priorities(self):
        c=fixture()
        for pc in zpath.WAIT:
            j=int(pc==0xec24)
            for i in range(j+2,8):
                for fee in (169,201):
                    row=tuple([1]*j+[625+k for k in range(j,i)]+[800+fee]*(7-i))
                    when=i,800 if i<7 else 0
                    reduced,(k,t)=zpath.adjust(c,(pc,0x1f412),row,when)
                    self.assertEqual(k,i)
                    self.assertEqual(t,793 if i<7 else 0)
                    self.assertEqual(reduced[:j+2],row[:j+2])
                    for n in range(j+2,7):
                        self.assertEqual(row[n]-reduced[n],7 if n<i else 9)
                    self.assertEqual(zpath.adjust(c,(pc,0x277e4),row,when),(row,when))
        c[10][0xec26]={0:617}
        self.assertEqual(zpath.adjust(c,(0xec26,0x1f412),row,when),(row,when))

    def test_orders(self):
        c=fixture()
        old=zpath.timer_retire.Proof(CAPS)
        new=zpath.Proof(CAPS)
        for key in c[3]:
            a=old.rectangles(c,key,{},verify=True)
            b=new.rectangles(c,key,{},verify=True)
            self.assertTrue(frontier.dominates(a,b))
            if key[1]==0x277e4:
                self.assertEqual(a,b)


if __name__=='__main__':
    unittest.main()
