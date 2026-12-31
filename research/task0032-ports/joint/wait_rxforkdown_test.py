from unittest import TestCase

from joint import wait_rxforkdown as d


class ForkDown(TestCase):
    def test_slow_denominator(self):
        row={'drive':'462400000000000000ff000100'}
        line=dict(last=8199,reserve=0,de=4,dx=31,vmax=2533,gain=147)
        step=dict(x=8197,base=False,join=False,rate=956,lead=3,energy=914280,
                  nextEnergy=457140,action='none',period=19608)
        item=d.transition(row,line,step,3)
        self.assertEqual(item['rate']+item['done'],1632)
        self.assertEqual(item['pending'],0)
        self.assertRaises(ValueError,d.transition,row,line,step|dict(x=8198),3)

    def test_deferred_direction(self):
        row={'drive':d.m.turn.DRIVE}
        line=dict(last=8199,reserve=0,de=4,dx=31,vmax=2533,gain=147)
        step=dict(x=8193,base=False,join=False,rate=1656,lead=4,energy=2742840,
                  nextEnergy=2285700,action='deferred',period=10105)
        self.assertEqual(d.transition(row,line,step,5)['pending'],-1)
        self.assertRaises(ValueError,d.transition,dict(drive='462400000000000000ff000100'),line,step,5)
        self.assertRaises(ValueError,d.transition,row,line,step,4)

    def test_inherited_off(self):
        self.assertEqual(d.early(28311194,1251,28318243),5653)
        self.assertRaises(ValueError,d.early,28311194,1251,28312590)
        self.assertRaises(ValueError,d.early,28311194,1252,28318243)

    def test_windows(self):
        self.assertEqual(sum(b-a for a,b in d.WINDOWS.values()),15)
        self.assertRaises(ValueError,d.graph,None,None,None,None,'turn')
