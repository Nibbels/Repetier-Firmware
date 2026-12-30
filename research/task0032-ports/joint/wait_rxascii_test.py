import unittest

from joint import wait_rxascii as w


class Window(unittest.TestCase):
    def setUp(self):
        self.ends = [10000+640*i for i in range(64)]

    def test_strict_boundary(self):
        self.assertEqual(w.window(self.ends),
                         dict(fromZ=24319,debt=34465,margin=10146,maxTail=11424))
        self.assertEqual(w.window(self.ends,0)['fromZ'],23040)
        self.assertEqual(w.window(self.ends,11424)['margin'],1)
        self.assertRaises(ValueError,w.window,self.ends,11425)
        self.assertEqual(w.window([v+123456 for v in self.ends]),w.window(self.ends))

    def test_invalid_batch(self):
        for ends in (self.ends[:-1],self.ends+[50960],self.ends[:50]+[42001]+self.ends[51:]):
            self.assertRaises(ValueError,w.window,ends)
        for tail in (-1,True,0.5):
            self.assertRaises(ValueError,w.window,self.ends,tail)

    def test_first_top(self):
        left = [w.remaining(100001,p,False) for p in range(65536)]
        self.assertEqual((min(left),max(left)),(34465,100000))
        self.assertTrue(all(w.remaining(100001,p,True)==100001 for p in range(65536)))

    def test_continuations(self):
        for ticks in (1,2,127,128,3000,34465,65536,65537,100001):
            for top in range(65536):
                after = w.remaining(ticks,top,False)
                self.assertEqual(ticks-after,min(ticks,top+1))
        for args in ((True,0,False),(0,128,False),(100002,65535,False),
                     (1,-1,False),(1,65536,False),(1,True,False),(1,42,1)):
            self.assertRaises(ValueError,w.remaining,*args)

    def test_sticky_does_not_spend_time(self):
        ticks = w.remaining(100001,65535,False)
        for _ in range(7):
            ticks = w.remaining(ticks,65535,True)
        self.assertEqual(ticks,34465)
        self.assertEqual(w.remaining(ticks,24318,False),10146)
        self.assertEqual(w.remaining(ticks,34463,False),1)
        self.assertEqual(w.remaining(ticks,34464,False),0)

    def test_four_waits(self):
        for n in range(4):
            self.assertEqual(w.retirements(n*34465),n+1)
            self.assertEqual(w.retirements((n+1)*34465-1),n+1)
        self.assertEqual(w.retirements(23040+w.LATE),3)
        for span in (-1,True,4*34465):
            self.assertRaises(ValueError,w.retirements,span)
