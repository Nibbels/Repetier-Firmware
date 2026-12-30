from unittest import TestCase

from joint import wait_rxslowfg as fg


def entry(i):
    at = fg.cut.CUTS[i]
    n = 29325+(at-fg.prior.BEGIN)//4096
    return dict(packet=i+123,at=at,firstByte=fg.cut.FIRST[i],counter=n%391,nextB=fg.date(n+1),
                samples=int(i>=9),ticks=0,high=128,unused=0,bed=dict(channel=1,target=0,request=0),
                targets=list(fg.cut.TARGETS if i else fg.cut.prior.TARGETS))


class SlowForeground(TestCase):
    def test_curves(self):
        self.assertEqual([fg.curve(entry(i)) for i in range(16)],['bedOff']+15*['narrow'])
        self.assertEqual(fg.window(fg.AT,fg.END),0)
        self.assertRaises(ValueError,fg.window,fg.AT-1,fg.END)
        self.assertRaises(ValueError,fg.window,fg.AT,fg.END+1)
        for key,value in dict(bed={},targets=[29537,29546],nextB=fg.BEGIN+1,
                              samples=2,ticks=1,high=0,unused=1,packet=124).items():
            with self.subTest(key=key):
                self.assertRaises(ValueError,fg.curve,entry(0)|{key:value})

    def test_feature(self):
        for i in range(16):
            expected = [29716,29912] if not i else [29912] if i<=8 else []
            self.assertEqual(fg.pressure(entry(i),fg.END),expected)
        self.assertRaises(ValueError,fg.pressure,entry(0)|dict(samples=1),fg.END)
        self.assertRaises(ValueError,fg.pressure,entry(1)|dict(samples=2),fg.END)
        self.assertRaises(ValueError,fg.pressure,entry(15),fg.END+1)
