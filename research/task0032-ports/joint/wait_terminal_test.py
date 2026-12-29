"""X44 #2995, late terminal compare and the eighth selection."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_terminal as w
from joint.wait_fault_test import sample


class Terminal(TestCase):
    def test_timing(self):
        for tx in (74,84):
            case,_ = sample(tx)
            initial = case[4].copy()
            rows = w.audit(case,{})
            self.assertEqual(len(rows),6 if tx==74 else 4)
            for pc,price,row in rows:
                self.assertEqual(row['timer']+row['tcnt1'],2996)
                self.assertEqual(row['agePlusCounter']-row['tcnt1'],3002)
                self.assertEqual(row['timer'],tx+618+price+84)
                self.assertEqual(row['third'],1280 if pc==hex(w.IN) else tx+618+price+34)
            self.assertEqual(case[4],initial)

    def test_fifth_byte(self):
        row = w.costs(sample(74)[0],w.IN,756)
        self.assertEqual(row,(693,1449,1450,1451,1456,1458,1460,1461))
        self.assertEqual(w.compare(row,1532,0),(0,[693,1531,2510,2594,2677]))
        self.assertEqual(w.compare(row,1531,0)[0].bit_count(),600)
        # Reinstating the pending-lease branch opens the third read.
        with patch.object(w,'TICKS',175):
            self.assertEqual(w.compare(row,1532,0)[0].bit_count(),518)

    def test_third_byte(self):
        row = w.costs(sample(74)[0],w.CLI,756)
        self.assertEqual(w.compare(row,1532,202),(0,[1448,1531,2511,2594,0]))
        self.assertEqual(w.compare(row,1532,201)[0],w.COMMON)
        self.assertEqual(w.compare(row,1531,202)[0].bit_count(),600)
        self.assertEqual(w.compare(row,1179,202)[0],w.COMMON)

    def test_full_price(self):
        for tx in (74,84):
            full = w.fallback(sample(tx)[0])
            self.assertEqual([r['third'] for r in full.values()],[1785+tx,2342+tx])
            self.assertEqual([r['below'] for r in full.values()],[115+tx,32+tx])

    def test_inputs(self):
        case,_ = sample()
        self.assertRaises(AssertionError,w.costs,case,w.CLI,796)
        self.assertRaises(AssertionError,w.costs,case,0x1168a,719)
        case[3][w.wire.g.Z,w.IN] ^= 1
        self.assertRaises(AssertionError,w.costs,case,w.IN,795)
