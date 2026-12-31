from unittest import TestCase

from joint import wait_rxforkidleflat as p


class ForkIdleFlat(TestCase):
    def setUp(self):
        self.limited=dict(rate=3503,reserve=3402**2,dx=31,horizon=27)
        self.even=dict(rate=3640,reserve=3640**2,dx=30,horizon=29)

    def test_first_handoff(self):
        end=p.next_energy(self.limited,2947**2,31)
        self.assertEqual(end,9141949)
        self.assertEqual(31999999//(2947+p.isqrt(end))+1,5361)

    def test_capacity(self):
        for left in (20,19,18,5,4,3):
            self.assertEqual(p.next_energy(self.limited,3503**2,left),3503**2)
        self.assertRaises(ValueError,p.next_energy,self.limited,3503**2,2)
        tie=self.limited|dict(reserve=3503**2-2*p.m.D)
        self.assertRaises(ValueError,p.next_energy,tie,3503**2,3)

    def test_grid(self):
        self.assertEqual(p.next_energy(self.even,3640**2,1),3640**2)
        for left in (-1,0,31):
            self.assertRaises(ValueError,p.next_energy,self.even,3640**2,left)
        self.assertRaises(ValueError,p.next_energy,self.even,3640**2+1,30)
        self.assertRaises(ValueError,p.next_energy,self.even|dict(reserve=0),3640**2,30)

    def test_next_timer(self):
        step=dict(x=8409,period=4396,kinds=['reuse'])
        r=dict(nextT=33028956,steps=[step],through=33033919,positive=[],nextA=None)
        paths=dict(reuse=dict(full=1382,minimum=235,head=163,anchor=[572,626],afterProbe=115))
        answer=p.timings({},r,paths)
        self.assertEqual(answer['margin'],1)
        self.assertRaises(ValueError,p.timings,{},r|dict(through=answer['excluded']),paths)

    def test_binding(self):
        self.assertRaises(ValueError,p.shape,dict(memory='0'*64),bytes(8736),[],[])
        self.assertRaises(ValueError,p.path,None,None,None,None,'brake')
