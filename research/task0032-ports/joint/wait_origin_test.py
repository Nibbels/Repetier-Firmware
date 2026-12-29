"""Cross-check each packet position and the two extra host-credit cases."""
from unittest import TestCase

from joint import wait_origin as w


class Origin(TestCase):
    def test_positions(self):
        result = w.check()
        self.assertEqual(sum(result['combinations'].values()),25*4*32)
        self.assertEqual(result['positions'],22)

    def test_releases(self):
        for s in range(-489,-485):
            for x in range(1,33):
                for j in (1,2):
                    row = w.paced(j,s,x)
                    begin = s+x-j*640
                    self.assertEqual(row['d']+640,begin)
                    if j==1:
                        self.assertEqual(row['o'],row['d'])
                        self.assertEqual(row['k'],begin)
                        self.assertLess(row['k'],s)
                        self.assertGreater(row['k']+640,s)
                    else:
                        # Give the first character every possible start,
                        # and K both zero wait and the latest UDR write.
                        for first in range(row['d'],row['o']+1):
                            for k in (first+640,max(first+640,-1355)):
                                self.assertLessEqual(k,row['k'])
                                self.assertLess(max(k+640,row['thirdWrite']),s)
                                self.assertGreater(k+1280,s)

    def test_three_rx(self):
        self.assertLess(-2000+3*82+4*5,-1728)
        self.assertGreater(-2000+3*82+74,-1720)
        self.assertLess(-2000+3*66+74,-1720)

    def test_parameters(self):
        for args in ((0,-486,1),(3,-486,1),(1,-490,1),(2,-485,1),(1,-486,33)):
            self.assertRaises(ValueError,w.paced,*args)
