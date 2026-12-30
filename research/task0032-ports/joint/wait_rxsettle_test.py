from itertools import product
from unittest import TestCase

from joint import wait_rxsettle as s


class Settle(TestCase):
    def test_combine(self):
        front = (243,244,246,247,249)
        old = dict(ret=[141,143,148,150,151],old=[170,171,172,233,234])
        new = dict(fresh=[170,171,172,233,234],minimum=59)
        for k in range(5):
            direct = [old['ret'][i]+front[j]+new['fresh'][h]
                      for i,j,h in product(range(k+1),repeat=3) if i+j+h<=k]
            self.assertEqual(s.charge(k,front,old,new),max(direct))
        self.assertRaises(ValueError,s.charge,4,front,old,new|{'minimum':4})
        self.assertRaises(ValueError,s.charge,True,front,old,new)
        self.assertEqual(s.charge(0,front,None,None),243)
        self.assertEqual(s.charge(0,front,old|{'old':[500]},None),500)

    def test_boundary(self):
        base = [554,556,561,617,619]
        self.assertEqual(s.envelope(base,498,578)['byRun'],[1256,1394,1478])
        base[2] += 23
        self.assertEqual(s.envelope(base,498,578)['byRun'][0],1279)
        base[2] += 1
        self.assertRaises(AssertionError,s.envelope,base,498,578)
        self.assertRaises(ValueError,s.envelope,base,498,579)

    def test_rates(self):
        for period,cost in ((640,166),(4096,498),(16384,578)):
            self.assertEqual(s.jobs(period)-s.jobs(period-1),cost)
        self.assertEqual(s.wall(770,3421),3420)
        self.assertRaises(ValueError,s.wall,770,3420)
        self.assertRaises(ValueError,s.jobs,-1)

    def test_inputs(self):
        for name in s.PINS:
            self.assertRaises(ValueError,s.load,name,('WAIT_RX'+name+' {}\n').encode())
