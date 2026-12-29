"""Reopen all 10,196 phases instead of relying on the residual masks."""
import unittest
from joint import zpath_four as four
from joint.timer_test import CAPS, COMMON, frontier, model


def fixture(tx):
    c=model()
    table={0x22b16:(199,200,202,204,206,208,209),
           0x1f414:(311,312,313,314,319,321,323)}
    rows={0xe7f6:(685,691,697,862,945,1372,1378),
          0xe802:(679,685,691,856,939,1366,1372),
          0x2d216:(839,850,851,853,855,1258,1264)}
    costs={0xe7f6:{0:505},0xe802:{0:499},0x2d216:{0:386}}
    inside={0x2d216:(839,850,851,853,855,856,858)}
    return (c[0],tx,c[2],dict.fromkeys(four.PAIRS,COMMON),table,{},*c[6:8],
            rows,c[9],costs,inside,*c[12:])


class TestFourth(unittest.TestCase):
    def test_orders(self):
        for tx,expected in ((84,(100,76,56)),(74,(60,36,16))):
            c=fixture(tx)
            def prices(cls):
                return frontier.summarize(c,{},evaluate=cls(CAPS).rectangles,verify=True)[0]
            before=prices(four.zpath_retry.Proof)
            self.assertEqual(tuple(before[k].bit_count() for k in sorted(four.PAIRS)),expected)
            self.assertFalse(prices(four.Proof))

    def test_late_branch(self):
        self.assertEqual(four.tail(four.SLOW,704),(1223,1306,2525,2843,2976))
        self.assertEqual(84+704+347+231+164,1530)
        self.assertEqual(84+704+349+231+164,1532)
        with self.assertRaises(AssertionError):
            four.tail(four.SLOW[:4]+(1188,1189,1190,1191,1192),704)
        with self.assertRaises(AssertionError):
            four.tail(four.SLOW,704+35)

    def test_untouched(self):
        c=fixture(84)
        old=four.zpath_retry.Proof(CAPS)
        new=four.Proof(CAPS)
        for k in c[3]:
            for a,b in zip(old.timelines(c,k,{}),new.timelines(c,k,{}),strict=True):
                if a!=b:
                    self.assertEqual((a[0],a[2:]),(b[0],b[2:]))
                    self.assertEqual(a[1][:3]+a[1][4:],b[1][:3]+b[1][4:])
                    self.assertEqual(a[2][0],0)
                    self.assertEqual(b[1][3],a[2][1]+347)
        c[10][0xe7f6][0]+=1
        key=0xe7f6,0x22b16
        self.assertEqual(list(old.timelines(c,key,{})),list(new.timelines(c,key,{})))


if __name__=='__main__':
    unittest.main()
