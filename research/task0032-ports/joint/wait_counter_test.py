"""Timer0 counter conditions and incomplete timing envelopes."""
from unittest import TestCase
from pathlib import Path
import runpy
import tempfile

from joint import wait_counter as c

CLEAN = dict(clear=True,stable=True,retained=False)


class Counters(TestCase):
    def test_inclusive(self):
        for lim in (1,76,86,87,90,129,130,1387,1408,1475,2400,2421,2433,16321):
            d = c.min_ticks(lim)
            for x in range(256):
                ocr = (x+d)%256
                self.assertGreaterEqual(c.state(x,ocr,**CLEAN),lim)
                if d:
                    self.assertLess(c.state(x,(ocr-1)%256,**CLEAN),lim)
        self.assertEqual(c.state(255,0,edge=21,**CLEAN),85)
        self.assertEqual(c.state(255,0,edge=22,**CLEAN),86)

    def test_no_inference(self):
        for flag in CLEAN:
            for v in (None,not CLEAN[flag]):
                self.assertEqual(c.state(250,40,**(CLEAN|{flag:v})),1)
        for q,o,e in ((0,0,0),(0,0,65),(255,256,2),(True,1,1),(-1,1,1)):
            self.assertRaises(ValueError,c.state,q,o,edge=e,**CLEAN)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root/'tools/task0032/avr_peripherals.py'
            f.parent.mkdir(parents=True)
            f.write_text('raise RuntimeError()')
            self.assertRaises(AssertionError,c.clocks,root)

    def test_old_equality(self):
        # The old match can appear even though OCF0A is still clear.
        root = Path(__file__).resolve().parents[3]
        f = root/'tools/task0032/avr_peripherals.py'
        if not f.exists() or c.sha256(f.read_bytes()).hexdigest()!=c.TIMER:
            self.skipTest('Reference peripheral model unavailable here')
        timer = runpy.run_path(str(f))['NormalTimer']
        dev = timer(8,64,0,0,(0,65),old_equality='retain-old-match')
        dev.write_ocr(0,38,1)
        self.assertEqual((dev.flags,dev.due(2)),(0,64))
        self.assertEqual(c.state(0,38,edge=63,**CLEAN),2495)
        self.assertEqual(c.state(0,38,edge=63,clear=True,stable=True,retained=True),1)

    def test_no_double_count(self):
        a,b,d = ['x','p',5,[[1,2],[86,1]]],['x','q',7,[]],['y','p',11,[[3,12],[257,1]]]
        r = c.alone([a,b,d])
        self.assertEqual(r['needTimer1'],[['x','q']])
        self.assertEqual(r['latestNeeded'],257)
        self.assertEqual(r['byTicks'][:3],[[0,3,23],[2,2,18],[4,1,7]])
        for bad in ([a,b,a],[a,b,d[:2]+[0,d[3]]],[a,['x','y',10,[[0,1]]]]):
            self.assertRaises(AssertionError,c.alone,bad)
