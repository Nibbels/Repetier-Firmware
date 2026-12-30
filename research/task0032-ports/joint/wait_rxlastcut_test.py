from unittest import TestCase

from joint import wait_rxlastcut as c, wait_rxfullcut_test as common


class LastCut(TestCase):
    def test_calendar(self):
        common.check_entries(self,c.block)
        self.assertEqual(c.block.initial,235)
        self.assertEqual(c.CLOCKS[c.CUTS[-1]][0],237)

    def test_correction(self):
        common.check_edges(self,c.block,False)
