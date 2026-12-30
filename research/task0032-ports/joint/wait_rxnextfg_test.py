import json
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxnextfg as fg


class NextForeground(TestCase):
    def setUp(self):
        self.mem = bytearray(8704)
        self.mem[0x42b] = 128
        self.mem[0x277] = 1
        self.base = fg.first.fields(self.mem)
        self.row = fg.fields(self.base,self.mem)

    def test_sample(self):
        for count in (0,2,3,255):
            self.mem[0x277] = count
            self.assertRaises(ValueError,fg.fields,self.base,self.mem)
        self.assertRaises(ValueError,fg.fields,self.base,self.mem[:-1])
        self.assertRaises(ValueError,fg.sample,(),self.mem,bytes(32))

    def test_original_cut(self):
        def replay():
            return fg.first.sample((),self.mem,bytes(32))
        with patch.object(fg.first,'replay',replay),patch.object(fg,'SAMPLE',return_value=self.base):
            self.assertEqual(fg.replay(),self.row)
            self.mem[0x277] = 2
            self.assertRaises(ValueError,fg.replay)

    def test_window(self):
        def line(row):
            return ('WAIT_RXNEXTCUT '+json.dumps(row,sort_keys=True)+'\n').encode()
        raw = line(self.row)
        self.assertEqual(fg.window(raw),self.row)
        for key in self.row:
            self.assertRaises(ValueError,fg.window,line(self.row|{key:None}))
        for invalid in (raw[:-1],raw+raw,line(self.base)):
            self.assertRaises(ValueError,fg.window,invalid)

    def test_last_counter(self):
        self.assertEqual(fg.first.stop.bound(196,194),390)
        self.assertRaises(ValueError,fg.first.stop.bound,196,195)
        self.assertEqual((fg.BEGIN,fg.END),(1176282,1975001))
        self.assertEqual(fg.CURVE,(219,221,223,225,227,229,233))
