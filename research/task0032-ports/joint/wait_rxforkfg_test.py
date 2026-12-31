from unittest import TestCase
from joint import wait_rxforkfg as f


class ForkFg(TestCase):
    def setUp(self):
        self.head=dict(at=27544678,pc=0x36304,sp=8687,irq=0,enabled=1,skip=False,ticks=0,
                       unused=0,high=128,temperature=[190.,210.],tool=0x2a1,
                       bed=dict(channel=1,target=0,request=0),drive='00',samples=2,
                       counter=377,nextB=f.DATE(33613),last22=[f.DATE(33612)],
                       cleared=24085542,wrap=24074778,flags3=12,mask3=2,mask5=0,
                       targets=[20104,20113])
        t=f.DATE(33640)+1000
        self.later=self.head|dict(ticks=257,at=t,counter=14,last22=[f.DATE(33640),t-1],
                                  nextB=f.DATE(33641))

    def test_return(self):
        self.assertEqual(f.state(self.head),33612)
        for changes in (dict(pc=0),dict(sp=8686),dict(ticks=1),dict(irq=1),dict(high=0),
                        dict(unused=1),dict(samples=3),dict(drive='01'),dict(temperature=[190,200]),
                        dict(counter=378),dict(last22=[0]),dict(nextB=f.DATE(33612))):
            self.assertRaises(ValueError,f.state,self.head|changes)

    def test_both_pending(self):
        def check(**updates):
            return f.pending(self.head,33626,27633396,self.later|updates)
        self.assertEqual(check(),self.later['at'])
        for changes in (dict(ticks=0),dict(ticks=1),dict(ticks=256),dict(samples=0),
                        dict(irq=1),dict(at=27633396),dict(counter=0),dict(nextB=0),
                        dict(last22=[f.DATE(33640),self.later['at']])):
            self.assertRaises(ValueError,check,**changes)
        self.assertRaises(ValueError,f.pending,self.head,33625,27633396,self.later)

    def test_cover(self):
        def check(**updates):
            return f.gates(self.head|updates,27547078,27633396,
                           dict(guards=[[[26021549,20104,27685748,1534630]],
                                        [[26031437,20113,27697860,1532502]]]))
        self.assertEqual(check(),[29220378,29230362])
        for changes in (dict(cleared=0),dict(wrap=0),dict(targets=[0,20113]),
                        dict(flags3=1),dict(mask3=0),dict(mask5=1)):
            self.assertRaises(ValueError,check,**changes)
