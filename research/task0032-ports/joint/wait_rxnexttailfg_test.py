from unittest import TestCase

from joint import wait_rxnexttailfg as fg


def state(at):
    n = 30498+(at-fg.BEGIN)//4096
    return dict(at=at,counter=n%391,nextB=fg.date(n+1),ticks=0,samples=0,high=128,unused=0)


class NextTailForeground(TestCase):
    def test_feature(self):
        head = state(fg.AT)
        self.assertEqual(fg.pressure(head,fg.END),[30694])
        self.assertRaises(ValueError,fg.pressure,head|dict(samples=2),fg.END)
        pending = state(fg.cut.CUTS[9])|dict(packet=168,ticks=256,targets=list(fg.cut.TARGETS),
                                          firstByte=fg.cut.FIRST[9])
        self.assertEqual(fg.curve(pending,head),'narrow')
        self.assertRaises(ValueError,fg.pressure,pending,fg.END)
        self.assertRaises(ValueError,fg.curve,pending,head|dict(samples=2))
        for key,value in dict(ticks=0,counter=195,nextB=fg.MID,targets=[],samples=1).items():
            with self.subTest(key=key):
                self.assertRaises(ValueError,fg.curve,pending|{key:value},head)

    def test_limits(self):
        self.assertEqual(fg.window(fg.AT,fg.END),0)
        self.assertRaises(ValueError,fg.window,fg.AT-1,fg.END)
        self.assertRaises(ValueError,fg.window,fg.AT,fg.END+1)
