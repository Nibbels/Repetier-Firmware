import json
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxfirstfg as fg


class FirstForeground(TestCase):
    def setUp(self):
        self.mem = bytearray(8704)
        self.mem[fg.SIGN] = 128
        self.row = fg.fields(self.mem)

    def test_feature_and_minimum(self):
        self.assertEqual(self.row['at'],455030)
        for pc in (fg.SIGN,fg.UNUSED,fg.stop.FEATURE):
            self.mem[pc] ^= 1
            self.assertRaises(ValueError,fg.fields,self.mem)
            self.mem[pc] ^= 1
        self.assertRaises(ValueError,fg.fields,self.mem[:-1])
        self.assertRaises(ValueError,fg.sample,(),self.mem,bytes(32))

    def test_cut_binding(self):
        def line(row):
            return ('WAIT_RXFIRSTCUT '+json.dumps(row,sort_keys=True)+'\n').encode()
        raw = line(self.row)
        self.assertEqual(fg.window(raw),self.row)
        for key in ('at','unused','feature','high','memory'):
            self.assertRaises(ValueError,fg.window,line(self.row|{key:None}))
        for invalid in (raw[:-1],raw+raw):
            self.assertRaises(ValueError,fg.window,invalid)

    def test_replay_reads_original_cut(self):
        def replay():
            self.assertEqual(fg.cut.sample((),self.mem,b''),19)
            return dict(previous=26998)
        with patch.object(fg.cut,'replay',replay),patch.object(fg,'SAMPLE',return_value=19):
            self.assertEqual(fg.replay(),self.row)
            self.mem[fg.stop.FEATURE] = 1
            self.assertRaises(ValueError,fg.replay)

    def test_last_counter(self):
        self.assertEqual(fg.stop.bound(19,176),195)
        self.assertRaises(ValueError,fg.stop.bound,19,177)
        self.assertEqual(fg.NEXT,1176282)
        self.assertEqual(fg.CURVE[:3],(219,221,223))
        self.assertLessEqual(max(fg.CURVE)+6,250)
