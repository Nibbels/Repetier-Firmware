from unittest import TestCase

from joint import wait_rxrisecut as c, wait_rxfullcut_test as common


class RiseCut(TestCase):
    def test_calendar(self):
        common.check_entries(self,c.block)
        self.assertEqual(c.block.initial,188)
        self.assertEqual(c.CLOCKS[c.CUTS[-1]][0],202)

    def test_correction(self):
        common.check_edges(self,c.block,False)
        self.assertEqual(c.EXTRA[18971299][:4],(197,5579,4074,4075))
