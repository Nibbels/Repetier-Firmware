from pathlib import Path
import sys
from unittest import TestCase

from joint import wait_rxmorecut as m, wait_rxpostcut_test as early


def entry(packet):
    at = m.CUTS[packet-98]
    _,_,_,b,o,*_ = m.CLOCKS[at]
    i = 28934+(at-m.fg.BEGIN)//4096
    return dict(packet=packet,at=at,firstByte=m.FIRST[packet-98],nextB=b,nextO=o,
                ticks=0,high=128,unused=0,samples=int(packet>98),counter=i%391,wrap=7297562,
                cleared=7308325,flags3=0,mask3=2,mask5=0,targets=[16803,16831])


class MoreCut(TestCase):
    def test_feature(self):
        rows = [entry(k) for k in range(98,107)]
        first,*following = [m.window(r) for r in rows]
        self.assertEqual(first[-1],9151784)
        self.assertLess(first[-1],m.FLAG)
        self.assertGreater(following[0][1],m.FLAG+m.grid.t.B_MAX)
        self.assertEqual(following[-1][-1],9935931)
        self.assertEqual(m.fg.pressure(rows[0],m.fg.END),[29130])
        self.assertEqual(m.fg.pressure(rows[1],m.fg.END),[])
        for key,val in dict(packet=97,firstByte=9136424,samples=2,targets=[10719,10731],
                            ticks=1,counter=-1,flags3=1,mask5=2,nextB=9134811).items():
            with self.subTest(key=key):
                self.assertRaises(ValueError,m.window,rows[0]|{key:val})
        self.assertRaises(ValueError,m.window,rows[1]|dict(at=m.FLAG+m.grid.t.B_MAX))

    def test_table(self):
        self.assertRaises(ValueError,m.table,{m.SOURCES[0]:bytes(8736)})
        self.assertEqual(m.prior.slot(74),5706)
        self.assertEqual(m.prior.slot(75),3171)
        self.assertEqual(m.motion.plan(73)['exitEnergy'],7673**2)
        self.assertEqual(m.motion.plan(74)['exitEnergy'],6821**2)
        self.assertRaises(ValueError,m.motion.locate,3201)

    def test_entries(self):
        states = [m.motion.cadence(*m.motion.locate(x),x) for x in m.STEPS]
        self.assertEqual([r['netE'] for r in states],[191,194,198,203,206,211,214,218,222])
        self.assertEqual([r['remaining'] for r in states],[17,11,8,5,1,28,22,20,16])
        for r in states:
            self.assertEqual((r['rate'],r['delay'],r['lead']),(7673,2086,17))

    def test_depths(self):
        down = (29,28,0x28484)
        up = (28,29,0x1707a)
        events = [(100,*down),(150,*up),(200,*down),(250,*up),(300,*down),(350,*up),
                  (400,*down),(450,*up),(500,*down),(550,*up),(600,*down),(720,*up),
                  (730,*down),(820,*up),(830,*down),(920,*up),(930,*down),
                  (990,28,27,0x28484),(995,27,28,0x1707a)]
        starts = (160,260,360,395,495,710,810,910,1000)
        windows = [(k,t,t+8) for k,t in enumerate(starts,98)]
        events = [(m.motion.AT+t,*rest) for t,*rest in events]
        windows = [(k,m.motion.AT+t,m.motion.AT+u) for k,t,u in windows]
        self.assertRaises(ValueError,m.queue,events[::-1],windows)
        self.assertRaises(ValueError,m.queue,events,windows[:-1])
        self.assertEqual(m.queue(events,windows)['minimum'],27)
        for last in ((m.motion.AT+995,27,28,0x28484),(m.motion.AT+995,26,27,0x1707a)):
            self.assertRaises(ValueError,m.queue,events[:-1]+[last],windows)


def compare(directory,report):
    rows = report['cuts']
    lines = {}
    for row in rows:
        n = row['n']
        for k,key in enumerate(('descriptorNow','successor','following'),n):
            raw = bytearray.fromhex(row[key])
            if k==n:
                raw[60:64] = m.motion.plan(k)['dx'].to_bytes(4,'little')
            assert lines.setdefault(k,bytes(raw))==raw
    assert set(lines)==set(range(63,75))
    for row in rows:
        raw = {k:v for k,v in row.items() if k not in ('step','packet','repeat','firstByte')}
        assert m.verify(raw,lines)==row
        for key in ('entryRate','primary','pending','phase','nextT','counter','samples',
                    'flags3','mask','lead','txenabled','reads','commands','top','remaining'):
            try:
                m.verify(raw|{key:raw[key]^1},lines)
            except (ValueError,AssertionError):
                continue
            raise AssertionError('Changed field allowed',key)
    actual = m.p.r.j.v.host.actual
    for ms,(pin,_) in actual.PINS.items():
        data = actual.load(directory/f'pause-{ms}.json',pin)
        for row in rows:
            early.replay(data,row)
            at = m.p.C+row['at']
            rises = sum(m.p.C<t<at and axis==0 and sign and up
                        for t,axis,sign,up,*_ in data['pulses'])
            assert 1402+rises==row['step']
            assert max(e for e in data['depths'] if e[0]<at)[2]==row['queue'][-1]


if __name__=='__main__':
    report = m.p.fg.s.load('MORECUT',Path(sys.argv[2]).read_bytes(),'30feb73c0b6f4f21148558a731208a1d96cfa8638d12355d8bdea1bfb14923cd')
    compare(Path(sys.argv[1]),report)
