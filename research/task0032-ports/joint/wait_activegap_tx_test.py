"""Negative controls for the two renewal windows."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activegap_tx as proof


class RenewalTX(TestCase):
    def test_shortcut(self):
        edges = {1:{2},2:{3},3:{2,4},4:set()}
        proof.controls(edges,1,4,{2,3})
        self.assertRaises(AssertionError,proof.controls,edges|{2:{3,4}},1,4,{2,3})
        self.assertRaises(AssertionError,proof.controls,edges|{3:{2}},1,4,{2,3})

    def test_separation(self):
        result = proof.separation(157,[673],[622])
        self.assertEqual(result['fromStore'],654)
        self.assertEqual(result['toSecond'],779)
        self.assertRaises(AssertionError,proof.separation,157,[640],[622])
        self.assertRaises(AssertionError,proof.separation,18,[673],[622])
        self.assertRaises(AssertionError,proof.separation,157,[673],[608])
        self.assertRaises(AssertionError,proof.separation,157,[673],[622-7*5])
        self.assertEqual(proof.separation(32,[641],[609])['fromStore'],641)

    def test_shift(self):
        for price in (74,78,84):
            for delay in range(641):
                self.assertLess(42+delay,price+622)
        # Losing the 32 clocks after the write makes a zero-margin
        # handover possible even with no interrupted instructions.
        self.assertEqual(42+640,74+608)

    def test_last_slot(self):
        self.assertIsNone(proof.w.ready(97)['tailBy'])
        self.assertEqual(proof.w.ready(98)['tailBy'],56695)
        with patch.object(proof.w.column,'WRITE',56):
            self.assertRaises(AssertionError,proof.separation,157,[673],[622])
