from itertools import product
from unittest import TestCase

from joint import wait_replyspace as w


class Room(TestCase):
    def test_notice(self):
        self.assertEqual(len(w.NOTICE),18)
        for initial in (7,11):
            row = w.space(initial,18,18)
            self.assertEqual((row['ack16'],row['before'],row['ack17']),
                             (initial+25,initial+43,initial+50))
            self.assertTrue(row['fits'])

    def test_boundary(self):
        for old in (7,11,13):
            limit = 49-old
            for first in range(limit+1):
                exact = w.space(old,first,limit-first)
                self.assertEqual((exact['extraLimit'],exact['before'],exact['ack17']),
                                 (limit,56,63))
                self.assertTrue(exact['fits'])
                self.assertFalse(w.space(old,first,limit-first+1)['fits'])
        self.assertTrue(w.space(13,18,18)['fits'])
        self.assertFalse(w.space(14,18,18)['fits'])

    def test_ring_formula(self):
        for tail,used in product(range(64),repeat=2):
            head = (tail+used)&63
            free = (tail-head-1)&63
            self.assertEqual(free,63-used)
            self.assertEqual(7<=free,used<=56)

    def test_retirement(self):
        for old,a,b in product(range(12),range(19),range(19)):
            peak = w.space(old,a,b)
            for retired in (0,1,old+a,old+a+7):
                before = old+a+7-retired+b
                self.assertLessEqual(before,peak['before'])
                self.assertGreaterEqual(63-before,9)

    def test_invalid(self):
        for v in (64,-1,True,0.5):
            for args in ((v,0,0),(7,v,0),(7,0,v)):
                self.assertRaises(ValueError,w.space,*args)


class Host(TestCase):
    def test_credits(self):
        self.assertEqual(w.credit(),dict(packets=259,maximum=40,first=104,remaining=23))
        for n in (14,274,True,17.0):
            self.assertRaises(ValueError,w.window,n)

    def test_all_five(self):
        for line in range(15,274):
            # The oldest possible outstanding response is line-4.
            expected = b''.join(('ok %d\r\n'%n).encode() for n in range(max(15,line-4),line+1))
            self.assertEqual(w.window(line),len(expected))
            self.assertLessEqual(len(expected)+23,63)
        self.assertEqual([w.window(n) for n in (16,17,99,100,103,104,273)],
                         [14,21,35,36,39,40,40])
