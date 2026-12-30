from unittest import TestCase

from joint import wait_rxbrakeend as t


class BrakeEnd(TestCase):
    service = dict(compb=1917,overflow=2109)
    prices = [555,557,558,734,791]

    def test_packet(self):
        for i,expected in enumerate(([1253,1511,1650],[1025,1283,1422])):
            row = t.apply(t.FIRST[i],3798920,4367799,self.service,self.prices)
            self.assertEqual(row['byRun'],expected)
            self.assertEqual(row['margin'],(62854,1095)[i])

    def test_last_flag(self):
        self.assertEqual(t.t.floor(3798920,1263,1402,1220),4367800)
        self.assertEqual(t.apply(t.FIRST[1],3798920,4366705,self.service,self.prices)['margin'],1)
        self.assertRaises(ValueError,t.apply,t.FIRST[1],3798920,4366704,self.service,self.prices)
        self.assertRaises(ValueError,t.apply,t.FIRST[0],3798920,4367799,self.service,[777,779,781,956,1013])
