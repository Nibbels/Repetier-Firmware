from unittest import TestCase

from joint import wait_rxfullfg as fg


def check_curves(test,b,expected):
    actual = []
    for k,t in enumerate(b.cuts):
        n = b.ticks[0]+(t-fg.date(b.ticks[0]))//4096
        i = sum(t>=a for a in b.heads)
        row = dict(packet=b.initial+k,at=t,firstByte=b.first[k],counter=n%391,
                   nextB=fg.date(n+1),ticks=0,samples=b.samples[i],high=128,unused=0,
                   bed=dict(channel=1,target=0,request=0),
                   targets=list(b.targets if i else b.previous.TARGETS))
        actual.append(fg.curve(row,b))
        for key,v in dict(packet=-1,ticks=256,bed={},targets=[]).items():
            test.assertRaises(ValueError,fg.curve,row|{key:v},b)
    test.assertEqual(actual,expected)
    for i,(lo,hi) in enumerate(fg.intervals(b)):
        test.assertEqual(fg.window(lo,hi,b),i)
        test.assertRaises(ValueError,fg.window,lo-1,hi,b)
        test.assertRaises(ValueError,fg.window,lo,hi+1,b)


class FullForeground(TestCase):
    def test_curves(self):
        check_curves(self,fg.cut.block,['narrow']*12)

    def test_deadlines(self):
        at = 14821732
        end = fg.END+fg.grid.t.B_MAX
        old = dict(at=at,through=end,timer3=fg.grid.checked(7297562,at,end,41830),
                   timer5=fg.grid.checked(7305242,at,end,41832))
        new = fg.guards(old,fg.AT,end,fg.cut.TARGETS)
        self.assertEqual(new['timer3']['guard'],19606810)
        self.assertRaises(ValueError,fg.guards,old,fg.AT,end+1,fg.cut.TARGETS)
        self.assertRaises(ValueError,fg.guards,old,fg.AT,end,[41829,48106])
