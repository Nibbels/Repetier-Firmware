from unittest import TestCase
from joint import wait_rxforkriserx as p


class RiseRx(TestCase):
    front=[176,177,179,181,183,185,209]

    def setUp(self):
        self.row=dict(at=28574590,mask=517,pending=0,nextA=None,nextB=28574426,
                      nextO=28590746,nextT=28579916,firstByte=28576434,through=28591793,
                      posts=[],curve='narrow',sticky=False,fifo=0,irq=0,enabled=1,skip=False,
                      packet=259,flags=4,active0=[['B',28574426]],compa=[[0,1,28574589]])

    def test_carry(self):
        cleared,old=p.carry(self.row,self.front)
        self.assertEqual(old,dict(flag=28574426,finish=28575120,margin=1314))
        self.assertEqual(cleared,self.row|dict(nextB=28578522,flags=0,active0=[]))
        for changes in (dict(flags=5),dict(active0=[]),dict(nextB=28574425),
                        dict(firstByte=28575120),dict(nextT=28575120),dict(nextO=28575120),
                        dict(mask=519),dict(packet=258),dict(curve='bedOff')):
            self.assertRaises(ValueError,p.carry,self.row|changes,self.front)

    def test_quiet(self):
        row=self.row|dict(packet=252,flags=0,active0=[])
        self.assertEqual(p.carry(row,self.front),(row,None))

    def test_timer_separation(self):
        steps=[p.rise.step(237,k) for k in (8,9)]
        clock=dict(heavy=339,service=dict(compa=900))
        base=dict(head=163,anchor=[684,742],full=2120,afterProbe=115,read=[527,577])
        plain=dict(head=163,anchor=[572,626],full=1987,afterProbe=115)
        paths=dict(baseOld=base,baseNew=base,plain=plain)
        result=p.timers(self.row,steps,paths,clock,self.front)
        self.assertEqual(result['separation'],12)
        self.assertEqual(result['active']['beforeNext'],3425)
        for changes in (dict(full=2132),dict(read=[527,684]),dict(afterProbe=128)):
            altered=paths|dict(baseOld=base|changes)
            self.assertRaises(ValueError,p.timers,self.row,steps,altered,clock,self.front)
