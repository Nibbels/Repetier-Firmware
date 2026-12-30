from unittest import TestCase

from joint import wait_rxforkx as x


class ForkX(TestCase):
    def test_queue(self):
        self.assertEqual(x.line(0,191),192)
        self.assertEqual(x.line(200,220),221)
        self.assertEqual(x.line(200,221),223)
        self.assertEqual(x.line(275,233),235)
        self.assertEqual(x.line(275,236),238)
        self.assertEqual([x.line(500,i) for i in range(236,241)],[None]*4+[238])
        self.assertEqual(x.shift(3,3,2,0x28484),2)
        self.assertEqual(x.shift(0,0,1,0x1707a),1)
        self.assertRaises(ValueError,x.shift,0,0,-1,0x28484)
        self.assertRaises(ValueError,x.shift,40,40,41,0x1707a)
        self.assertRaises(ValueError,x.shift,3,3,2,0x1707a)
        self.assertRaises(ValueError,x.entry,0,{},bytes(8736))

    def test_continuation(self):
        self.assertEqual(x.chunks(),[32769,32769,34463])
        for top in (100000,67231,34462,3000,0):
            for actual in range(65536):
                self.assertEqual(x.split(top,actual,False),max(0,top-actual))
                self.assertEqual(x.split(top,actual,True),top+1)

    def test_boundary(self):
        a,b=31147637,31247476
        self.assertEqual(x.barrier(a,b)['margin'],10601)
        self.assertEqual(x.barrier(a,b,13601)['margin'],1)
        self.assertRaises(ValueError,x.barrier,a,b,13602)
        self.assertRaises(ValueError,x.barrier,a,b-640)
        self.assertRaises(ValueError,x.check_warmup,a,b,[(a,0,1,0)],[])
