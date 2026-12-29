"""Joint terminal upper boundaries with the first RX due in TX."""
from unittest import TestCase

from joint import wait_direct as d
from joint.wait_fault_test import sample


class Direct(TestCase):
    def test_full(self):
        for tx in (74,84):
            case = sample(tx)[0]
            result = d.unrestricted(case)
            self.assertEqual((result['timer'],result['third']),(1415+tx,1786+tx))
            self.assertEqual(len(result['bySite']),5)
            self.assertEqual(result['bySite']['0x1168a']['third'],1364+tx)
            row = d.term.costs(case,d.CLI,795)
            t = result['timer']
            self.assertEqual(d.term.compare(row,t,505+tx)[0].bit_count(),115+tx)
            self.assertEqual(d.term.compare(row,t-2,506+tx)[0].bit_count(),4*tx+128)

    def test_continuous(self):
        for tx in (74,84):
            case = sample(tx)[0]
            values = d.continuous(case)
            self.assertTrue(values['excludesHeatWait'])
            self.assertEqual((values['shift'],values['third']),(tx-11,1269+tx))
            self.assertEqual(values['pre'][1],values['timer']-1)
            self.assertEqual(values['settings']['shift'],tx-18)
            self.assertEqual(values['cli']['f1'],651)
            self.assertRaises(AssertionError,d.row,case,'any',618,d.HEAT)
            self.assertRaises(AssertionError,d.row,case,'any',617,d.OTHER)

    def test_no_credit_for_heatwait(self):
        case = sample(74)[0]
        self.assertEqual(d.row(case,'hotendZeroValid',618,d.HEAT)['third'],1482)
        self.assertEqual(d.row(case,'bedZero',618,d.HEAT)['third'],1480)
        for k,prices in d.fees().items():
            self.assertEqual(prices[2]-prices[1],76)
        case[3][d.s.Z,d.CLI] ^= 1
        self.assertRaises(AssertionError,d.unrestricted,case)

    def test_interval(self):
        for tx in (74,84):
            rows = d.audit(sample(tx)[0])
            self.assertEqual(rows['intervalAtLeast40'][0]['shift'],tx+2)
            self.assertTrue(all('Long' not in x['mode'] for x in rows['regular']))
