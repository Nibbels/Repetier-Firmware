from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforklate8 as late


class Late8(TestCase):
    def setUp(self):
        self.calendar=late.wide.grid.calendar(late.FIRST-559,late.wide.END+319)
        self.clock=dict(service=dict(compb=1566,overflow=1652))
        self.paths=dict(cancel=dict(anchor=[625,748]))
        self.paths.update({kind:dict(ret=[215,217,218],minFull=3563) for kind in late.TURNS})
        self.single=[583,585,587,717,774,776]
        pair=[753,755,757,932,989,991]
        self.classes=dict(plain=(late.FIRST,late.wide.END+319,0,pair),
                          turn=(late.FIRST,late.wide.END+319,183,[194,230,232,345,402,404]),
                          after=(late.FIRST,late.wide.END+319,231,pair))

    def check(self,delta=0):
        return late.reads(delta,self.calendar,self.clock,self.classes,self.paths,self.single)

    def test_calendar_all_phases(self):
        peaks=[0,0,0]
        for delta in range(-320,320):
            result=self.check(delta)
            cases=[125,126,131]
            if delta>=7:
                cases.append(124)
            if delta<=-27:
                cases.append(127)
            if delta>=263:
                cases.append(130)
            self.assertEqual(result['singleNeeded'],[[i,0,'after'] for i in sorted(cases)])
            peaks=list(map(max,zip(peaks,result['byRun'])))
        self.assertEqual(peaks,[1274,1701,1840])

    def test_latest_flag(self):
        self.assertEqual(self.check()['bounds'],dict(reti7=81416,flag8=81489,
                                                    earliest9=85083,latestFresh=85081))
        with patch.object(late,'LOW8',81489),self.assertRaisesRegex(ValueError,'B33633'):
            self.check()
        with patch.object(late,'HIGH8',83464),self.assertRaisesRegex(ValueError,'last byte'):
            self.check(263)

    def test_anchor_tie(self):
        self.paths['cancel']['anchor'][0]-=2
        with self.assertRaisesRegex(ValueError,'last byte'):
            self.check(319)

    def test_missing_first_rx(self):
        with patch.object(late,'REL8',81280),self.assertRaisesRegex(ValueError,'mandatory RX'):
            self.check(319)

    def test_no_shifted_timer(self):
        self.calendar=tuple([(i,t+1,p) for i,t,p in seq] for seq in self.calendar)
        with self.assertRaisesRegex(ValueError,'calendar'):
            self.check(1)

    def test_phases(self):
        for delta in (-321,320,True):
            with self.assertRaises(ValueError):
                self.check(delta)
