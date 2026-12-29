"""X44 #2995, independent integer phase walk and Timer1 boundaries."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_stop_gap as gap
from joint.wait_fault_test import sample


def brute(p,t):
    # One explicit timer state per phase. The first overflow at `o`
    # fixes both the delay to COMPB and its position in the frame.
    duration = {0x246d0:149,0x33072:227}[p]
    offsets = {0x246d0:(0,5,7,9,12,14,16),0x33072:(0,1,2,3,4,5,10)}[p]
    bad,worst = 0,[0]*4
    for o in range(1,16385):
        flag = 1<<(o-1)
        if not (flag&gap.COMMON):
            continue
        b = 1+(o+63)%4096
        cost = (654,740,723,723)[((b-o-64)//4096)%4]
        todo = {(0,False,False,False)}
        while todo:
            count,x,y,z = todo.pop()
            when = 1246+offsets[count+x+y+z]+x*cost+y*85+z*duration+count*82
            if not x and when>=b:
                todo.add((count,True,y,z))
            if not y and when>=o:
                todo.add((count,x,True,z))
            if not z and when>=t:
                todo.add((count,x,y,True))
            if when+33>=(count+2)*640:
                bad |= flag
            else:
                worst[count] = max(worst[count],when)
                if when+82>=(count+1)*640:
                    todo.add((count+1,x,y,z))
    return bad,worst


class StopGap(TestCase):
    def test_explicit_phases(self):
        for p,t,below in ((gap.M,1247,10196),(gap.P,1330,104)):
            row = tuple(1246+x-gap.stop.FULL[p][0] for x in gap.stop.FULL[p])
            for n in (1179,t-1,t):
                bits,latest = brute(p,n)
                self.assertEqual((bits,latest),gap.orders(row,p,n))
                self.assertEqual(bits.bit_count(),10196 if n==1179 else below if n<t else 0)

    def test_qualified(self):
        for tx in (74,84):
            cases = gap.audit(sample(tx)[0],{})['cases']
            for p,k,end in ((gap.M,1155,2479),(gap.P,1246,2551)):
                info = cases[hex(p)]
                self.assertEqual(info['bedZeroValid']['earliest'],tx+k)
                self.assertEqual(info['boundary']['end'],end)
                for data in info.values():
                    self.assertEqual(data['agePlusCounter']-data['tcnt1'],3002)
                    self.assertLess(data['selections'][3]+82,2560)

    def test_threshold(self):
        self.assertEqual(gap.check(gap.P,1220)['earliest'],1221)
        self.assertEqual(gap.check(gap.P,1221)['earliest'],1305)
        for p in (gap.M,gap.P):
            self.assertEqual(gap.check(p,1178)['earliest'],1179)
            self.assertRaises(AssertionError,gap.check,p,1247)
        with patch.dict(gap.TICKS,{gap.P:236}):
            self.assertRaises(AssertionError,gap.check,gap.P,1246)

    def test_mismatch(self):
        case,_ = sample()
        case[3][gap.stop.Z,gap.P] ^= 1
        self.assertRaises(AssertionError,gap.audit,case,{})
        self.assertRaises(AssertionError,gap.audit,sample()[0],{gap.M:[]})
