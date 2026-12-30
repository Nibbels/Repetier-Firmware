from unittest import TestCase

from joint import wait_rxbrakefg as fg


class BrakeForeground(TestCase):
    def test_feature_posts(self):
        for end in (fg.BEGIN,fg.END):
            self.assertEqual(fg.posts(0,end),[27566,27761])
        for end in (fg.BEGIN-1,fg.END+1,fg.END*1.0,True):
            self.assertRaises(ValueError,fg.posts,0,end)
        self.assertEqual(fg.cut.date(27957),fg.END+1)

    def test_previous_sample(self):
        for count in (-1,1,2,3,False,0.0):
            self.assertRaises(ValueError,fg.posts,count,fg.END)
        self.assertEqual(fg.cut.MASKED[fg.MASK-0xa35],0)
        self.assertRaises(ValueError,fg.evidence,b'WAIT_RXCRUISEFG {}\n')

    def test_n50(self):
        first = 3622829
        last = first+21*640
        self.assertLessEqual(fg.BEGIN,first)
        self.assertLess(last+1246,fg.cut.date(27776))
        self.assertLess(fg.cut.date(27776),last+1919)
        self.assertLessEqual(last+1919,fg.END)
        self.assertEqual(fg.THERMAL,(392,394,396,398,400,402,404))
