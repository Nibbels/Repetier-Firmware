from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase

from joint import wait_rxhighcut as h, wait_rxpostcut_test as early


class HighCut(TestCase):
    def test_positions(self):
        self.assertEqual((h.slot(48),h.slot(64)),(4016,5056))
        self.assertEqual(h.locate(2378),(48,0))
        self.assertEqual(h.locate(2590),(54,0))
        self.assertEqual(h.locate(2591),(55,0))
        self.assertEqual(h.locate(2622),(56,0))
        self.assertEqual(h.locate(2651),(56,0))
        self.assertEqual(h.locate(2652),(56,1))
        self.assertEqual(h.locate(2682),(57,0))
        self.assertEqual(h.plan(55)['gain'],60*h.D)
        self.assertEqual(h.plan(56)['gain'],31*h.D)
        self.assertRaises(ValueError,h.locate,2377)
        for args in ((47,0),(65,0),(55,1),(56,2),(56,False)):
            self.assertRaises(ValueError,h.plan,*args)

    def test_cadence(self):
        expected = [(133,23,2),(138,21,22),(142,14,12),(146,13,21),(150,7,21),
                    (154,4,16),(157,1,3),(162,17,8),(167,9,6),(171,8,24),
                    (175,1,4),(178,30,0),(182,24,3),(187,21,24)]
        for x,values in zip(h.STEPS,expected,strict=True):
            state = h.cadence(*h.locate(x),x)
            self.assertEqual((state['netE'],state['remaining'],state['phase']),values)
            self.assertEqual((state['rate'],state['lead'],state['delay']),(7673,17,2086))
        self.assertRaises(ValueError,h.cadence,56,0,2652)
        self.assertRaises(ValueError,h.cadence,56,1,2651)

    def test_history(self):
        self.assertRaises(ValueError,h.table,bytes(8736),bytes(8736))
        for n in range(48,52):
            old = h.p.r.grid.plan(n)
            current = h.plan(n)
            self.assertEqual(current['first'],old['first'])
            self.assertLess(old['exitEnergy'],current['exitEnergy'])
            self.assertEqual(current['exitEnergy'],old['ceiling'])


def compare(directory,report):
    rows = report['dispatchers']+report['cuts']+report['extra']
    lines = {}
    for row in rows:
        n = row['n']
        for k,key in enumerate(('descriptorNow','successor','following'),n):
            raw = bytearray.fromhex(row[key])
            if k==n:
                raw[60:64] = h.plan(k)['dx'].to_bytes(4,'little')
                if row['repeat']:
                    raw[1] = 32
            assert lines.setdefault(k,bytes(raw))==raw
    assert sha256(b''.join(lines[n] for n in range(48,65))).hexdigest()==h.TABLE
    for row in rows:
        raw = {k:v for k,v in row.items() if k not in ('step','packet','repeat','firstByte')}
        assert h.verify(raw,lines)==row
        for key in ('entryRate','primary','pending','phase','nextT','counter','samples'):
            try:
                h.verify(raw|{key:raw[key]^1},lines)
            except (ValueError,AssertionError):
                continue
            raise AssertionError('Changed field allowed',key)
    actual = h.p.r.j.v.host.actual
    for ms,(pin,_) in actual.PINS.items():
        data = actual.load(directory/f'pause-{ms}.json',pin)
        for row in rows:
            early.replay(data,row)
            rises = sum(h.p.C<t<row['at']+h.p.C and axis==0 and sign and up
                        for t,axis,sign,up,*_ in data['pulses'])
            assert 1402+rises==row['step']


if __name__=='__main__':
    report = h.p.fg.s.load('HIGHCUT',Path(sys.argv[2]).read_bytes(),'9d46e5db448d8dce71c334e4bf624fb49e789bfa43b0cdb2cfe92c824d6b81f8')
    compare(Path(sys.argv[1]),report)
