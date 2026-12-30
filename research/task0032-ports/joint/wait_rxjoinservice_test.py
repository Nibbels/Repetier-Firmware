from unittest import TestCase

from joint import wait_rxjoinservice as m


class JoinService(TestCase):
    def test_pulses(self):
        self.assertEqual(m.delays(1599),{'0':[1778,5938,10128],'1':[1842,6002,10192],
                                          '2':[1906,6066,10256]})
        self.assertRaises(ValueError,m.delays,1600)
        self.assertRaises(ValueError,m.delays,-1)

    def test_sample(self):
        rule = dict(compb=1917,overflow=2109)
        self.assertEqual(m.sample(1305,4300,rule,563,407,85),4020)
        self.assertRaises(ValueError,m.sample,1585,4300,rule,563,407,85)
        self.assertRaises(ValueError,m.sample,1305,8192-1917,rule,563,407,85)

    def test_top(self):
        self.assertEqual(m.t.service.service(4212,14700,True),13721)
        low,high = m.t.timer.interval(dict(full=4212,afterProbe=115,head=163,anchor=[575,625]),
                                      14659,1220,13721)
        self.assertEqual((low,high),(15230,29605))

    def test_sources(self):
        for name,pin in m.PINS.items():
            self.assertRaises(ValueError,m.s.load,name,b'{}\n',pin)
