from unittest import TestCase

from joint import wait_rxdebt as d


DRIVE='46240000000000000001000100'


def start():
    return dict(packet=81,n=44,step=2270,phase=18,lead=18,pending=0,mask=517,
                remaining=16,energy=53383141,rate=7306,reserve=46526041,horizon=0xffffffff,
                drive=DRIVE,firstByte=7387396,nextT=7373673)


class Debt(TestCase):
    def test_reverse(self):
        self.assertTrue(d.deferred(DRIVE,-1))
        self.assertTrue(d.deferred(DRIVE,0))
        for n in (-2,1,2):
            self.assertFalse(d.deferred(DRIVE,n))
        self.assertRaises(ValueError,d.deferred,DRIVE,65535)
        for i,v in ((9,255),(10,1),(11,0)):
            raw=bytearray.fromhex(DRIVE)
            raw[i]=v
            self.assertFalse(d.deferred(raw.hex(),-1))
            self.assertRaises(AssertionError,d.trajectory,start()|dict(drive=raw.hex()))

    def test_cancel(self):
        plan=d.trajectory(start())
        self.assertEqual(plan['advance'],[[2271,-1]])
        self.assertEqual(plan['base'],[2277])
        self.assertEqual(plan['lead'],17)
        self.assertEqual(d.name(2271,0),'minus')
        self.assertEqual(d.name(2277,255),'cancel')
        for k in range(2271,2282):
            self.assertEqual(d.energy(k)-d.energy(k+1),457140)
        for key in ('phase','lead','horizon','rate'):
            self.assertRaises(ValueError,d.trajectory,start()|{key:0})

    def test_windows(self):
        paths={k:dict(anchor=[639 if k=='cancel' else 572],afterProbe=115) for k in d.NAMES}
        self.assertEqual(d.following(paths,start())['earliest'],7404678)
        row=dict(packet=83,nextT=7591992,firstByte=7590790)
        self.assertEqual(d.following(paths,row)['earliest'],7606562)
        self.assertRaises(ValueError,d.following,paths,row|dict(nextT=7591579))
        self.assertEqual(d.period(2316),2346)
        for k in (2270,2282,2317,2340,2346,True):
            self.assertRaises(ValueError,d.period,k)
