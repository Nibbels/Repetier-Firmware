from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from joint import wait_coldpair as pair


class ColdPair(TestCase):
    def test_bad_archive(self):
        with TemporaryDirectory() as work:
            p = Path(work) / 'bad.zip'
            p.write_bytes(b'')
            for n in pair.INPUTS:
                with self.assertRaisesRegex(ValueError, n):
                    pair.image(p, n)

    def test_records(self):
        r = {k:dict(preHost=dict(markers=[], count=1), boundaries=[1])
             for k in ('wrongBoard', 'restart', 'blank', 'pattern')}
        self.assertEqual(pair.compare(r, deepcopy(r)), r)
        for key in r:
            other = deepcopy(r)
            other[key]['preHost']['markers'].append(1)
            self.assertRaises(AssertionError, pair.compare, r, other)
            other.pop(key)
            self.assertRaises(AssertionError, pair.compare, other, other)

    def test_observer(self):
        img = SimpleNamespace(
            addr=lambda k: 0x7c3, board='RF2000-X44',
            symbols=dict(main=0x359cc, outputsAdmitted=0x7c3,
                         delayMicroseconds=1, micros=2, delay=3, millis=4),
            code={1:(), 2:(), 3:(), 4:(),
                  pair.HALT:(2,'rjmp',('.-2',),''),
                  pair.BEGIN:(4,'call',(),'<UsbSerial::begin()>'),
                  pair.LOOP:(4,'call',(),'<serviceTransportFailure()>')})
        probe = SimpleNamespace(mem=bytearray(512), present=False)
        with self.assertRaises(pair.cold.Done):
            pair.observer(img)(probe, pair.HALT)
        for pc in (pair.HALT,pair.BEGIN,pair.LOOP):
            old = img.code[pc]
            img.code[pc] = (2,'nop',(),'')
            self.assertRaises(AssertionError, pair.observer, img)
            img.code[pc] = old
        img.symbols['millis'] = 1
        self.assertRaises(AssertionError, pair.observer, img)
