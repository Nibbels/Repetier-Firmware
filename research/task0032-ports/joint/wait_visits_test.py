from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_visits as v


class Visits(TestCase):
    def test_mask_and_skip(self):
        for on in (0,1):
            for skip in (False,True):
                row = [10,0xe802,0x93a8,on,skip,0x98,32,1,1,1,0xc63,0]
                self.assertEqual(v.selected(row),bool(on and not skip))
                row[-1] = 26
                with self.assertRaises(AssertionError):
                    v.selected(row)
                row[5] = 0xb8
                if on and not skip:
                    self.assertTrue(v.selected(row))
                else:
                    with self.assertRaises(AssertionError):
                        v.selected(row)

    def test_timer_foreground_survives_nested_tx(self):
        cpu = v.Visits.__new__(v.Visits)
        cpu.sent,cpu.sites,cpu.calls = [1],[],[('main',10)]
        cpu.cy,cpu.pc,cpu.fg = 40,4*17,None
        cpu.mem = bytearray(0x1690)
        cpu.flag,cpu.get,cpu.skip = lambda b:1,lambda a,k:0,False
        cpu.mem[0xc1] = 0xb8
        with patch.object(v.watch.Observed,'boundary',side_effect=[True,True,False]):
            cpu.boundary(0x93aa)
            cpu.pc,cpu.cy = 4*26,120
            cpu.boundary(0xe802)
            cpu.cy,cpu.skip = 181,True
            cpu.boundary(0xe802)
        self.assertEqual([r[2] for r in cpu.sites],[0x93aa]*2)
        self.assertEqual([r[-1] for r in cpu.sites],[26,0])
        self.assertEqual([v.selected(r) for r in cpu.sites],[True,False])
        self.assertEqual(cpu.calls,[('main',10)])

    def test_idle_control(self):
        row = [10,0xec26,0x91e0,1,False,0x98,32,0,0,0,0,0]
        self.assertTrue(v.selected(row))
        for index,bad in [(1,0),(7,64),(8,-1),(9,41),(11,17)]:
            control = row.copy()
            control[index] = bad
            with self.assertRaises(ValueError):
                v.selected(control)

    def test_unknown_trace(self):
        with TemporaryDirectory() as work:
            for ms in v.watch.DELAYS:
                (Path(work)/f'pause-{ms}.visits').write_bytes(b'[[],[]]\n')
                with self.assertRaises(ValueError):
                    v.checked(work,ms)
            for ms in (True,0.0,1,'0'):
                with self.assertRaises(ValueError):
                    v.checked(work,ms)
