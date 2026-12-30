import struct
import unittest

from joint import wait_activeascii as a, wait_activeascii_host as host


class Ascii(unittest.TestCase):
    def test_slices(self):
        pre,_ = a.p.loss.profile()
        lines = pre.splitlines(keepends=True)
        self.assertEqual(lines[-1],host.RESET)
        total = 0
        for line in lines:
            want = {(i,j+1) for i in range(len(line)) for j in range(len(line)) if i<=j}
            self.assertEqual(set(a.chunks(line)),want)
            total += len(want)
        self.assertEqual(total,384)
        self.assertEqual(4*total,1536)
        for data in (b'',b'\n',b'x',b'x\ny\n',b'x'*14+b'\n'):
            self.assertRaises(ValueError,a.chunks,data)

    def test_loaded_coordinate(self):
        raw = a.fields(4)[10]
        near = struct.pack('<f',9.4)
        self.assertEqual(int.from_bytes(raw,'little'),int.from_bytes(near,'little')+1)
        for data in (raw,near):
            x, = struct.unpack('<f',data)
            self.assertEqual(int(a.d.direct.job.scaled(x)+.5),1432)

    def test_loop_cut(self):
        calls = dict.fromkeys(a.READERS,a.gap.PUMP)|{0x364c2:0x341e8,0x364c6:0xf3c4}
        g = {a.HEAD:set(a.READERS),0x364c2:{0x364c6}}
        self.assertEqual(a.cut(g,calls),5)
        g[a.HEAD].add(a.HEAD)
        self.assertRaises(ValueError,a.cut,g,calls)

    def test_time_from_host(self):
        h = host.exercise()
        lengths = [4,10,5,13,14,5,5,12]
        self.assertEqual(sum(lengths),h['asciiBytes'])
        self.assertEqual(a.clocks(lengths,47523),dict(ticks=[59443,97843],ms=[6,8]))
        self.assertEqual(a.clocks(lengths,1279+82)['ms'],[3,6])
        self.assertRaises(ValueError,a.clocks,lengths[:-1],47523)
