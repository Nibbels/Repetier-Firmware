from unittest import TestCase

from joint import wait_rxlatefg as f


class LateForeground(TestCase):
    def test_synchronization_gap(self):
        self.assertEqual(f.window(6862605,7297561),0)
        self.assertEqual(f.window(7355838,8381145),1)
        for start,end in ((6862604,6862605),(6862605,7297562),(7297561,7355838),
                          (7355837,7355838),(7355838,8381146),(7355838,7355837)):
            with self.subTest(start=start,end=end):
                self.assertRaises(ValueError,f.window,start,end)

    def test_pressure(self):
        row = dict(at=6491105,counter=320,nextB=6492890,samples=0,ticks=0,unused=0,high=128)
        self.assertEqual(f.pressure(row,f.BEGIN-1),[])
        self.assertEqual(f.pressure(row,f.BEGIN),[28543])
        self.assertEqual(f.pressure(row,f.END),[28543,28739])
        for k,v in dict(samples=1,ticks=256,counter=319,nextB=6492891,high=1,unused=1).items():
            self.assertRaises(ValueError,f.pressure,row|{k:v},f.END)
        row.update(at=7355838,counter=140,nextB=7357146)
        self.assertEqual(f.pressure(row,7582425),[])
        self.assertEqual(f.pressure(row,7582426),[28739])
        self.assertRaises(ValueError,f.pressure,row,f.END+1)

    def test_dispatch(self):
        pc,sp,pin = f.cut.PINS[7355838]
        row = dict(at=7355838,pc=pc,sp=sp,memory=pin,irq=0,enabled=1,skip=False,fifo=0,
                   tool=0x2a1,temperature=[190.,210.],queue=[3756,9,0,31],
                   drive='46240000000000000001000100',bed=dict(channel=1,target=0,request=0),
                   counter=140,nextB=7357146,samples=0,ticks=0,unused=0,high=128,
                   wrap=7297562,cleared=7308400,flags3=12,mask3=2,mask5=0,targets=[10719,10731])
        f.check(row,2)
        for k,v in dict(pc=0x36306,sp=sp-3,tool=0,ticks=1,samples=2,temperature=[210.,210.],
                        queue=[3756,9,0,0],cleared=7297561,flags3=13,mask5=2).items():
            self.assertRaises((ValueError,AssertionError),f.check,row|{k:v},2)
