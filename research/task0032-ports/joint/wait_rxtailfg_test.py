from unittest import TestCase

from joint import wait_rxtailfg as fg


def entry(i):
    at = fg.cut.CUTS[i]
    n = 30107+(at-fg.BEGIN)//4096
    return dict(packet=i+139,at=at,firstByte=fg.cut.FIRST[i],counter=n%391,nextB=fg.date(n+1),
                samples=1 if not i else 2 if i<10 else 0,ticks=0,high=128,unused=0,
                bed=dict(channel=1,target=0,request=0),
                targets=list(fg.cut.TARGETS if i else fg.cut.prior.TARGETS))


class TailForeground(TestCase):
    def test_curves(self):
        self.assertEqual([fg.curve(entry(i)) for i in range(20)],['bedOff']+19*['narrow'])
        for i,(lo,hi) in enumerate(fg.INTERVALS):
            self.assertEqual(fg.window(lo,hi),i)
            self.assertRaises(ValueError,fg.window,lo-1,hi)
            self.assertRaises(ValueError,fg.window,lo,hi+1)
        for key,value in dict(bed={},targets=[35775,35800],nextB=fg.BEGIN+1,
                              samples=2,ticks=1,high=0,unused=1,packet=140).items():
            with self.subTest(key=key):
                self.assertRaises(ValueError,fg.curve,entry(0)|{key:value})

    def test_feature(self):
        self.assertEqual(fg.pressure(entry(0),fg.MID-1),[30107])
        self.assertEqual(fg.pressure(entry(1),fg.MID-1),[])
        for i in range(10):
            self.assertRaises(ValueError,fg.pressure,entry(i),fg.MID)
        self.assertEqual(fg.pressure(entry(10),fg.END),[])
