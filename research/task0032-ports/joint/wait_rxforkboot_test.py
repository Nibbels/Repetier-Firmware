from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkboot as p


class ForkBoot(TestCase):
    def test_all_entries(self):
        self.assertEqual(set(p.PINS),set(p.motion.CUTS))
        self.assertEqual(len(set(p.PINS.values())),4)
        self.assertEqual(set(p.PINS),{0,200,275,500})

    def test_both_pins(self):
        raw=bytes(8736)
        row=dict(at=20,memory=sha256(raw).hexdigest())
        key=sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()
        with patch.dict(p.PINS,{0:key}),patch.dict(p.motion.CUTS,{0:(20,row['memory'])}):
            self.assertEqual(p.checked(0,row,raw),row)
            self.assertRaises(ValueError,p.checked,0,row|dict(at=21),raw)
            self.assertRaises(ValueError,p.checked,0,row|dict(fifo=1),raw)
            self.assertRaises(ValueError,p.checked,0,row,raw[:-1])
            self.assertRaises(ValueError,p.checked,0,row,raw[:-1]+bytes([1]))
