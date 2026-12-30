from unittest import TestCase

from joint import wait_rxturnfg as fg


def entry(i):
    at = fg.cut.HEADS[i]
    n = (at-fg.BEGIN)//4096
    return dict(at=at,ticks=0,high=128,unused=0,samples=2-2*i,
                counter=n,nextB=fg.date(29326+n))


class TurnForeground(TestCase):
    def test_decision(self):
        for i,(lo,hi) in enumerate(fg.INTERVALS):
            self.assertEqual(fg.window(lo,hi),i)
            self.assertRaises(ValueError,fg.window,lo-1,hi)
            self.assertRaises(ValueError,fg.window,lo,hi+1)
            row = entry(i)
            self.assertEqual(fg.pressure(row,hi),[])
            for k,v in dict(samples=1,ticks=1,counter=-1,high=127,unused=1,nextB=hi).items():
                with self.subTest(key=k):
                    self.assertRaises(ValueError,fg.pressure,row|{k:v},hi)
        self.assertRaises(ValueError,fg.pressure,entry(0),fg.MID)

    def test_guards(self):
        end = fg.END+fg.grid.t.B_MAX
        at = fg.grid.fg.AT
        old = dict(at=at,through=end,timer3=fg.grid.checked(7297562,at,end,16803),
                   timer5=fg.grid.checked(7305242,at,end,16831))
        result = fg.guards(old,fg.AT,end,fg.cut.TARGETS)
        self.assertEqual(result['timer3']['old'],11598106)
        self.assertGreater(result['timer5']['guard'],fg.date(30107))
        self.assertRaises(ValueError,fg.guards,old,fg.AT,end+1,fg.cut.TARGETS)
        self.assertRaises(ValueError,fg.guards,old,fg.AT,end,[16802,23131])
