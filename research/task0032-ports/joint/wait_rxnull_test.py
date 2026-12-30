import unittest
from unittest.mock import patch
from joint import wait_rxnull as n


class Pressure(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(n.twelfth(n.CURVE),1279)
        self.assertEqual(n.twelfth((284,287)),1280)
        self.assertEqual(n.twelfth(n.front.CURVES['noHeater']),1294)

    def test_distinct_slots(self):
        self.assertEqual(73+602+n.CURVE[1]+286+33,1280)
        self.assertEqual(n.timeline.carry.charge([(529,286)],n.CURVE,73,fresh=False),1279)
        self.assertGreater(n.timeline.carry.charge([(529,286)],n.CURVE,73),1279)
        self.assertGreater(n.timeline.carry.charge([(529,286)],n.CURVE,74,fresh=False),1279)

    def test_calendar_changes(self):
        with patch.object(n.timeline.carry,'flags',return_value=[(529,287)]):
            self.assertRaises(AssertionError,n.twelfth,n.CURVE)
        with patch.object(n.timeline,'PERIOD',3000):
            self.assertRaises(AssertionError,n.twelfth,n.CURVE)
