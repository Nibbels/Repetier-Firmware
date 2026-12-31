from unittest import TestCase
from unittest.mock import patch
from joint import wait_rxforkfgspan as p


class ForegroundSpan(TestCase):
    def test_latest_opening(self):
        row=dict(at=20,enabled=True,irq=0,skip=False,fifo=0,reads=5000,received=5000,
                 sticky=False,nextT=80)
        def select(**updates):
            return p.choose({10:row|dict(at=10),20:row|updates,25:dict(irq=1),30:dict(irq=0)},
                            12,30,5000)
        self.assertEqual(select(),row)
        for changes in (dict(sticky=True),dict(fifo=1),dict(at=19),dict(reads=4999),
                        dict(received=5001),dict(nextT=20),dict(irq=1),dict(skip=True)):
            self.assertRaises(ValueError,select,**changes)

    def test_keep_old_flags(self):
        # Paused 200 ms, N257. Both requests precede the new entry.
        row=dict(at=27673369,nextB=27673306,nextO=27673242,last22=[27669210],
                 last23=[27656858],nextA=None,mask=517,flags=5)
        self.assertEqual(p.timer0(row),[['B',27673306],['O',27673242]])
        self.assertEqual(p.timer0(row|dict(at=27673240,flags=2)),[])
        for changes in (dict(flags=1),dict(flags=4),dict(mask=519),dict(last22=[0]),
                        dict(nextA=27673322),dict(mask=0)):
            self.assertRaises(ValueError,p.timer0,row|changes)

    def test_post_changes_price(self):
        flags=dict(flags3=12,samples=1,temperature=[190.,210.],tool=0x2a1,
                   targets=[26605,26622],bed={},drive='00',high=128,unused=0)
        date=p.f.DATE(34017)
        head=flags|dict(at=date-10000,ticks=0)
        row=flags|dict(at=date+2000,ticks=257)
        def check(bits):
            after=flags|dict(at=date+28000,ticks=bits,irq=0,counter=6,
                             last22=[date+6*4096,date+25000],nextB=date+7*4096)
            return p.prices(head,row,date+22000,{after['at']:after},{})
        with patch.object(p.f,'state',return_value=34014),patch.object(p.f,'gates',return_value=[]):
            self.assertEqual(check(257)['curve'],'narrow')
            for bits in (0,1,256):
                self.assertEqual(check(bits)['curve'],'bedOff')
            row['at']=date-1
            self.assertRaises(ValueError,check,257)

    def test_pending_tov3(self):
        flags=dict(samples=1,temperature=[190.,210.],tool=0x2a1,targets=[7659,7667],
                   bed={},drive='00',high=128,unused=0,ticks=0,mask3=2,mask5=0,wrap=24074778)
        head=flags|dict(at=24083320,flags3=13,cleared=7308325)
        row=flags|dict(at=24099773,flags3=12,cleared=24085592)
        clock=dict(guards=[[[22835574,7659,24420236,1614222]],
                           [[22845473,7667,24430373,1613813]]])
        with patch.object(p.f,'state',return_value=32767):
            self.assertEqual(p.prices(head,row,24115603,{},clock)['curve'],'narrow')
            for changes in (dict(cleared=24074778),dict(flags3=13),dict(mask3=0),dict(ticks=1)):
                self.assertRaises(ValueError,p.prices,head,row|changes,24115603,{},clock)
