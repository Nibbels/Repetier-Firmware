from unittest import TestCase

from joint import wait_rxbrakehot as h


class BrakeHot(TestCase):
    service = dict(compb=1917,overflow=2109)
    prices = [777,779,781,956,1013]

    def test_limit_at_last_end(self):
        self.assertEqual(h.selection(),1246)
        for t in h.FIRST:
            row = h.packet(t,3553514,4328701,self.service,self.prices)
            self.assertEqual(row['byRun'],[1248,1505,1644])
        # Moving the last first-read deadline onto B27776 admits the paired ADC.
        t = 3637978-h.selection()-21*640
        self.assertRaises(ValueError,h.packet,t,3553514,4328701,self.service,self.prices)

    def test_following_packet_needs_more(self):
        self.assertRaises(ValueError,h.packet,4289587,3553514,4328701,self.service,self.prices)
        self.assertRaises(ValueError,h.packet,h.FIRST[0],h.FIRST[0],4328701,self.service,self.prices)
        self.assertRaises(ValueError,h.packet,h.FIRST[-1],3553514,4236159+1918,self.service,self.prices)

    def test_input(self):
        for name,pin in h.PINS.items():
            self.assertRaises(ValueError,h.s.load,name,b'{}\n',pin)
