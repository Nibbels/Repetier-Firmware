from unittest import TestCase

from joint import wait_rxnextspan as n


class NextSpan(TestCase):
    def test_calendar_overlap(self):
        prior = dict(lastEnd=1174362,window=dict(compb=1187,overflow=1273))
        self.assertEqual(n.schedule(prior),[1278682,1409754,1540826,1671898,1802970,1934042])
        self.assertRaises(AssertionError,n.schedule,prior|dict(lastEnd=n.BEGIN+n.prev.TAIL))
        prior['window']['compb'] = n.BEGIN-1159898
        self.assertRaises(AssertionError,n.schedule,prior)

    def test_long_and_short(self):
        common = dict(full=2142,head=163,afterProbe=115)
        paths = {k:common|dict(anchor=[a,a]) for k,a in [('first',689),('long',575),('short',575)]}
        timer = n.movement(944809,paths,n.prev.fg.CURVE,n.END)
        self.assertEqual(timer['count'],345)
        self.assertEqual(timer['excluded'],1975205)
        self.assertEqual(n.movement(944809,paths,n.prev.fg.CURVE,1975205)['count'],346)
        self.assertRaises(ValueError,n.movement,944809,paths,n.prev.fg.CURVE,1984401)
        paths['short']['afterProbe'] = 160
        self.assertRaises(AssertionError,n.movement,944809,paths,n.prev.fg.CURVE,n.END)

    def test_two_profiles(self):
        broad = [604,606,608,779,836]
        self.assertEqual(n.deadlines(broad,True),[1221,1561,1700])
        self.assertRaises(AssertionError,n.deadlines,broad,False)
        narrow = [555,557,558,730,787]
        self.assertEqual(n.deadlines(narrow,False),[1258,1512,1651])
        self.assertEqual(n.deadlines(narrow,True),[1172,1512,1651])

    def test_inputs(self):
        for name,pin in n.PINS.items():
            self.assertRaises(ValueError,n.s.load,name,b'{}\n',pin)
