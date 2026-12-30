from unittest import TestCase

from joint import wait_rxlatelease as g


class LateLease(TestCase):
    def test_wrap(self):
        for counter in (0,65531,65535,65536,65537):
            for d in (5,6,12499,12500):
                self.assertEqual(g.lift(counter,(counter+d)%65536),counter+d)
            for d in (-1,0,4,12501):
                self.assertRaises(ValueError,g.lift,counter,(counter+d)%65536)
        for t in (True,65536,-1):
            self.assertRaises(ValueError,g.lift,65400,t)

    def test_deadlines(self):
        self.assertEqual(g.END,8381145)
        for start,n,wrap,guard,counts in ((10331616,10719,7297562,10040602,[12419,6477]),
                                          (10339106,10731,7305242,10051354,[12461,6519])):
            row = g.deadline(start,g.AT,g.END+g.t.B_MAX,n)
            self.assertEqual(row['unwrapped'],65536+n)
            self.assertEqual((row['wrap'],row['guard'],row['left']),(wrap,guard,counts))
            self.assertEqual(g.deadline(start,g.AT,guard-1,n)['left'][1],5)
            self.assertRaises(ValueError,g.deadline,start,g.AT,guard,n)
            self.assertRaises(ValueError,g.deadline,start,g.AT,wrap-1,n)

    def test_data(self):
        self.assertRaises(ValueError,g.sample,g.META,bytes(8704),bytes(32))
        self.assertRaises(ValueError,g.targets,[])
        self.assertRaises(ValueError,g.post.grid.base.load,'POSTLEASE',b'{}\n',g.PREVIOUS)
