from unittest import TestCase

from joint import wait_rxhighfg as f


def head():
    pc,sp,pin = f.cut.PINS[f.AT]
    return dict(at=f.AT,pc=pc,sp=sp,memory=pin,irq=0,enabled=1,skip=False,fifo=0,
                reads=1740,received=1740,queue=[4536,21,10,29],drive='46240000000000000001000100',
                tool=673,temperature=[190.,210.],bed=dict(channel=1,target=0,request=0),
                wrap=7297562,cleared=7308325,flags3=12,mask3=2,mask5=0,targets=[16803,16831],
                ticks=0,high=128,unused=0,samples=0,counter=9,nextB=8422106)


class HighForeground(TestCase):
    def test_bounds(self):
        self.assertEqual(f.window(8421651,9982681),0)
        for a,b in [(8421650,8421651),(8421651,9982682),(9050749,9050748)]:
            self.assertRaises(ValueError,f.window,a,b)

    def test_pressure(self):
        row = head()|dict(at=7706678,counter=226,nextB=7709402)
        self.assertEqual(f.pressure(row,8381145),[])
        self.assertEqual(f.pressure(row,8381146),[28934])
        self.assertEqual(f.pressure(row,f.END),[28934,29130])
        self.assertRaises(ValueError,f.pressure,row|dict(samples=1),f.END)
        self.assertEqual(f.pressure(head(),9183961),[])
        self.assertEqual(f.pressure(head(),9183962),[29130])
        self.assertRaises(ValueError,f.pressure,head(),f.END+1)

    def test_return(self):
        self.assertEqual(f.dispatch(head(),1),[29130])
        for k,v in dict(pc=0x36306,sp=8684,ticks=256,samples=2,nextB=8422107,
                        temperature=[210.,210.],queue=[0,0,0,0],tool=0,flags3=13,mask5=2,
                        mask3=0,targets=[16802,16831],counter=10).items():
            with self.subTest(field=k):
                self.assertRaises(ValueError,f.dispatch,head()|{k:v},1)

    def test_guards(self):
        old = dict(at=f.lease.AT,through=8383673)
        for k,t,w in zip(('timer3','timer5'),f.lease.prior.START,(10719,10731),strict=True):
            old[k] = f.lease.deadline(t,old['at'],old['through'],w)
        result = f.guards(old,head())
        self.assertEqual(result['timer3']['old'],10040602)
        self.assertEqual(result['timer5']['old'],10051354)
        self.assertEqual(result['timer3']['remaining'],[12413,6305])
        self.assertEqual(result['timer5']['remaining'],[12471,6363])
        self.assertRaises(ValueError,f.guards,old,head()|dict(targets=[10498,16831]))
        self.assertRaises(ValueError,f.guards,old|dict(through=8381145),head())
