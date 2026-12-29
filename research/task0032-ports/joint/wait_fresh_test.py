from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_fresh as f


class Activation(TestCase):
    def test_timing(self):
        for own,tx,out in ((8629,74,28459),(8629,84,28639),(15270,74,40450),(15270,84,40630)):
            self.assertEqual(f.wall(own,tx),out)
            budget = f.deadline(own,tx)
            self.assertEqual(budget['top'],out+4536)
            self.assertEqual(budget['top']+budget['reserve'],47338)
            for i,age in enumerate(budget['maxAge']):
                target = (i+2)*3001
                self.assertEqual(target-age,budget['top'])
                self.assertLess(f.timing.first(f.NOMINAL,target-age-1),budget['top'])
        self.assertEqual(f.deadline(15270)['maxAge'][-2:],[2850,5851])
        self.assertEqual(f.timing.first(47338,51017-3001),47338)
        self.assertRaises(AssertionError,f.deadline,50000)
        for args in ((True,),(-1,),(1,75)):
            self.assertRaises(ValueError,f.wall,*args)

    def test_priority_and_second_opening(self):
        for points,tx,tail in product(((392,394,396,398),(1,393,395,397),(1,164,165,166)),
                                      (74,84),(213,483,485)):
            row = f.bound(tail,points,tx)
            self.assertTrue(row['covered'])
            # Place one A before any RX or after the first three RX.
            for index in range(4):
                t = tx+tail
                count = 0
                for i,own in enumerate(points):
                    if i==index:
                        t+=231
                        continue
                    self.assertLessEqual(t+own+33,row['reads'][count])
                    t+=82
                    self.assertLessEqual(t+own,row['ends'][count])
                    count+=1
                self.assertEqual(count,3)
        # A at the one instruction before CLI delays RX1 past the whole grant.
        self.assertTrue(f.bound(485,[1,446,448,450])['covered'])
        self.assertFalse(f.bound(485,[1,447,449,451])['covered'])
        self.assertFalse(f.bound(485,[1,3,5,486])['covered'])
        self.assertRaises(ValueError,f.bound,485,[1,1,2,3])
        self.assertRaises(ValueError,f.bound,485,[1,2,3])

    def test_partition(self):
        fg = {0xe438:[392,394,396,398]}
        timer = {0xec24:167,0xe802:485}
        data = {(0xec24,0xe438):2,(0xe802,0xe438):3,(0x28454,0xe438):5,(0x31478,0xf08c):6}
        self.assertEqual(f.classify(data,fg,timer,84),[[3,10],[1,2],[1,3],[1,5]])
        with self.assertRaises(AssertionError):
            f.classify(data,fg,{**timer,0x28454:1},84)

    def test_reports(self):
        with patch.object(f.d.accept,'checked',return_value={}):
            self.assertRaises(ValueError,f.inputs,b'',b'{}')
