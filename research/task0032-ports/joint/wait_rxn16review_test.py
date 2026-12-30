from unittest import TestCase

from joint import wait_rxn16review as review


def sample(delays):
    at = [(640*i,i) for i in range(22)]
    reads = [(t,t+(delays[i] if i<len(delays) else 60),b) for i,(t,b) in enumerate(at)]
    rows = [(t,r-33,r+49) for t,r,_ in reads]
    return at,reads,rows


class N16Review(TestCase):
    def test_tied_ends(self):
        self.assertEqual(review.packet(*sample([640,640,90]),[640,1280,1370]),(640,2))
        self.assertRaises(ValueError,review.packet,*sample([640,640,90]),[640,1280,1369])
        self.assertRaises(ValueError,review.packet,*sample([640,640,640]),[1279,1919,1919])
        self.assertEqual(review.packet(*sample([639,639,90]),[639,1280,1370]),(639,0))

    def test_individual_deadline(self):
        self.assertEqual(review.packet(*sample([1259,800,250]),[1259,1517,1656]),(1259,2))
        self.assertRaises(ValueError,review.packet,*sample([1260,800,250]),[1259,1517,1656])
        self.assertRaises(ValueError,review.packet,*sample([1280,800,250]),[1300,1517,1656])

    def test_negative_controls(self):
        for part in range(3):
            values = sample([])
            values[part][4] = (*values[part][4][:-1],1000)
            self.assertRaises(ValueError,review.packet,*values,[1279,1919,1919])
            self.assertRaises(ValueError,review.packet,*[r[:21] for r in sample([])],[1279,1919,1919])

    def test_inputs(self):
        for name,pin in review.PINS.items():
            self.assertRaises(ValueError,review.s.load,name,b'{}\n',pin)
