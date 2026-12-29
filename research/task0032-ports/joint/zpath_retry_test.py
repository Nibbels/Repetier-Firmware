"""Reopen the three #2995 gate pairs and allow every original order."""
import unittest
from joint import zpath_retry as z
from joint.timer_test import CAPS, COMMON, frontier, model


def fixture():
    c=model()
    table={0x1331e:(206,208,209,211,216,218,220),
           0x22b16:(199,200,202,204,206,208,209),
           0x32fe0:(1,301,302,304,305,307,309)}
    split={0x32fe0:((1,300,302,304,305,307,309),(1,301,302,303,304,305,307))}
    pairs={(z.FIRST,p):COMMON for p in table}
    costs={z.FIRST:{1:561,2:563}}
    inside={z.FIRST:(175,177)}
    rows={z.FIRST:(619,789,800,802,923,1306,1433)}
    return (*c[:3],pairs,table,{},*c[6:8],rows,c[9],costs,inside,*c[12:]),split


class TestRetry(unittest.TestCase):
    def test_orders(self):
        c,split=fixture()
        def prices(cls):
            return frontier.summarize(c,split,evaluate=cls(CAPS).rectangles,verify=True)[0]
        self.assertEqual({hex(p):v.bit_count() for (_,p),v in prices(z.zpath.Proof).items()},
                         {'0x1331e':10196,'0x22b16':10196,'0x32fe0':9})
        self.assertFalse(prices(z.Proof))

    def test_fees(self):
        c,split=fixture()
        old=z.zpath.Proof(CAPS)
        new=z.Proof(CAPS)
        for k in c[3]:
            for a,b in zip(old.timelines(c,k,split),new.timelines(c,k,split),strict=True):
                self.assertEqual((a[0],a[2:]),(b[0],b[2:]))
                i,t=a[2]
                self.assertEqual(a[1][:i],b[1][:i])
                if i<7:
                    self.assertIn(a[1][i]-t,(166,198))
                    discount=3 if a[1][i]-t==166 else 43
                    self.assertEqual(tuple(n-discount for n in a[1][i:]),b[1][i:])
        c[10][z.FIRST]={1:560,2:562}
        for k in c[3]:
            self.assertEqual(list(old.timelines(c,k,split)),list(new.timelines(c,k,split)))

    def test_add_one(self):
        self.assertEqual(z.requested(),(2048034285,32065535,131070))
        self.assertEqual((0xffffffff+1)&0xffffffff,0)
        self.assertGreater((0xfffffffe+1)&0xffffffff,0)
        for stamp in range(65536):
            self.assertTrue(0<512+stamp<=131070)
            self.assertTrue(0<65535+stamp<=131070)

    def test_compare(self):
        # Even two worst prior peers cannot approach the variable TOP
        # on a split retry. Missing the bound on entry would matter.
        self.assertLess(4+1567+5+10+236*5+2*1567,z.LIMIT)
        self.assertLess(z.LIMIT+1500+84+231+85+848+4*82,32768)
        late=32768
        self.assertGreater(max(late+128,32768),32768)
        self.assertLess(max(late+128,32768)-late,1500)


if __name__=='__main__':
    unittest.main()
