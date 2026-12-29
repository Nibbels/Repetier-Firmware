"""Re-open the two critical pairs and check the wrap and slot boundaries."""
import unittest

from joint import timer_warm as warm
from joint.timer_test import CAPS, COMMON, model


def fixture(pc=warm.WARM):
    base = model()
    fg = {0x277e4:(7,8,304,309,310,311,312),0x33266:(2,3,303,304,306,307,309)}
    split = {0x33266:((2,3,302,304,306,307,309),(2,3,303,304,305,306,307))}
    masks = {(pc,p):COMMON for p in fg}
    row = {pc:(740,746,752,917,1000,1427,1433)}
    j,t = warm.CASES[pc]
    return (*base[:3],masks,fg,{},*base[6:8],row,base[9],{pc:{j:t}}, {},*base[12:]),split


class Compare(unittest.TestCase):
    def test_orders(self):
        data,split = fixture()
        prior = warm.timer_phase.Proof(CAPS)
        current = warm.Proof(CAPS)
        for key in data[3]:
            bits = 0
            for b in prior.rectangles(data,key,split,verify=True).values():
                bits |= b
            self.assertEqual(bits.bit_count(),5 if key[1]==0x277e4 else 4)
            self.assertEqual(current.rectangles(data,key,split,verify=True),{})

    def test_slots(self):
        for pc,(j,_) in warm.CASES.items():
            data,split = fixture(pc)
            key = pc,0x277e4
            old = warm.timer_phase.Proof(CAPS)
            current = warm.Proof(CAPS)
            observed = set()
            first = old.timelines(data,key,split)
            second = current.timelines(data,key,split)
            for x,y in zip(first,second,strict=True):
                i,t = x[2]
                if i<7 and x[1][i]-t==202:
                    observed.add(i)
                if i<j+2 or i==7 or x[1][i]-t!=202:
                    self.assertEqual(x,y)
                    continue
                self.assertEqual(y[2],(i,t-7))
                self.assertEqual(tuple(a-b for a,b in zip(x[1],y[1],strict=True)),
                                 (0,)*j+(7,)*(7-j))
            self.assertTrue({j,j+1,j+2}<=observed)
            # A different cap invalidates the deduction, even if it is
            # just one clock shorter than the original linked cap.
            data[10][pc][j] -= 1
            self.assertEqual(list(old.timelines(data,key,split)),
                             list(current.timelines(data,key,split)))

    def test_after_wrap(self):
        warm.possible(205)
        with self.assertRaises(AssertionError):
            warm.possible(256)
        for sample in range(65536):
            end = (sample+205) % 65536
            if end+128>=65536:
                # The shared no-overflow condition excludes this sum.
                continue
            for request in (0,1,3000,0xfeff,0xff00,100000):
                split = 32768 if request>=0xff00 else request
                top = max(end+128,min(sample+1,split))
                if sample<=end:
                    self.assertEqual(top,end+128)
                elif request<0xff00:
                    self.assertGreaterEqual(top,request)
                else:
                    self.assertGreater(top-end-113-4,25000)


if __name__=='__main__':
    unittest.main()
