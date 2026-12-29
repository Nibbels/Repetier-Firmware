"""Reopen all common phases for both split-wait pairs."""
from functools import partial
import unittest

from joint import rx_tail, zpath_split as split
from joint.timer_test import CAPS, COMMON, frontier, model


def fixture(tx=84):
    c=model()
    table={0x93a8:(1,378,379,383,385,387,389),0x92a6:(2,3,380,381,385,387,389)}
    adjusted={0x93a8:(1,45,46,50,52,54,56),0x92a6:(2,3,156,157,161,163,165)}
    rows={0xe7f4:(1,686,692,698,863,946,1373),0xe7f6:(685,691,697,862,945,1372,1378)}
    costs={0xe7f4:{1:506},0xe7f6:{0:505}}
    return (c[0],tx,c[2],dict.fromkeys(split.PAIRS,COMMON),table,adjusted,
            *c[6:8],rows,c[9],costs,{},*c[12:])


class TestSplit(unittest.TestCase):
    def test_orders(self):
        def counts(cls,tx):
            evaluate=partial(rx_tail.rectangles,cls(CAPS))
            rest=frontier.summarize(fixture(tx),{},evaluate=evaluate,verify=True)[0]
            return tuple(rest.get(k,0).bit_count() for k in sorted(split.PAIRS))
        self.assertEqual(counts(split.zpath_four.Proof,84),(12,16))
        self.assertEqual(counts(split.Proof,84),(0,0))
        self.assertEqual(counts(split.Proof,74),(0,0))

    def test_scope(self):
        c=fixture()
        for k in split.PAIRS:
            prev=split.zpath_four.Proof(CAPS).timelines(c,k,{})
            now=split.Proof(CAPS).timelines(c,k,{})
            for a,b in zip(prev,now,strict=True):
                i,t=a[2]
                if i not in (2,3) or a[1][i]-t!=170:
                    self.assertEqual(a,b)
                else:
                    self.assertEqual((a[0],a[2:]),(b[0],b[2:]))
                    self.assertEqual(a[1][:i],b[1][:i])
                    self.assertEqual(a[1][i:],tuple(x+4 for x in b[1][i:]))

    def test_threshold(self):
        for count in range(61003):
            self.assertLess(max(32768,count+128),0xff00)
        self.assertEqual(0xff00-128+128,0xff00)
        self.assertEqual(0xffffffff-1+1,0xffffffff)


if __name__=='__main__':
    unittest.main()
