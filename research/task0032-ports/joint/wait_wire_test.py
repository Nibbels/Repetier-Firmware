"""Third byte, strict RX bounds and exact X44 phase intervals at shutdown."""
from unittest import TestCase

from joint import wait_wire as w
from joint.wait_fault_test import sample


class Wire(TestCase):
    def test_costs(self):
        for tx in (74,84):
            result = w.audit(sample(tx)[0])
            self.assertEqual([r['extra'] for r in result.values()],
                             [n+tx-84 for n in (168,45,435,439,53)])
            self.assertEqual([r['timer'] for r in result.values()],
                             [n+tx-84 for n in (2409,1463,2493,2494,1466)])
            for r in result.values():
                self.assertEqual(r['timer']+r['tcnt1'],2996)
                self.assertEqual(r['agePlusCounter']-r['tcnt1'],3002)
                self.assertGreater(r['below'],0)

    def test_phase_limits(self):
        c = sample()[0]
        self.assertEqual([v['phases'] for v in w.alternatives(c).values()],[10196,10000,9668])
        r = w.costs(c,0x27812)
        self.assertIsNone(w.early(r,byte3=1530))
        self.assertEqual(w.early(r,byte3=1531)['firstAfter'],1664)
        self.assertEqual(w.early(r,byte3=1662)['count'],3)
        self.assertEqual(w.early(r,byte3=1663)['count'],2)
        self.assertEqual(w.early(r,byte2=1579,byte3=2250)['count'],2)
        self.assertEqual(w.early(r,byte2=1580,byte3=2250)['count'],1)

    def test_late_b(self):
        r = w.costs(sample()[0],0x27812)
        for e,n in ((250,10196),(251,196),(438,49),(439,0)):
            self.assertEqual(w.prefixes(r,e),w.orders(r,e))
            bits,_ = w.prefixes(r,e)
            self.assertEqual(bits.bit_count(),n)
            if e==251:
                self.assertEqual(bits,w.COMMON&(w.phase.visible(2,1580)|w.phase.visible(4,1580)))

    def test_no_new_parent(self):
        case,_ = sample()
        case[10][w.g.Z][1]=626
        self.assertRaises(AssertionError,w.audit,case)
        case,_ = sample()
        case[4][0x1168a]=(711,713,715,717,718,720,725)
        self.assertRaises(AssertionError,w.audit,case)
