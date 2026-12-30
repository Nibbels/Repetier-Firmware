from unittest import TestCase

from joint import wait_rxflowcut as c, wait_rxfullcut_test as common


class FlowCut(TestCase):
    def test_calendar(self):
        common.check_entries(self,c.block)
        self.assertEqual(c.block.initial,219)
        self.assertEqual(c.CLOCKS[c.CUTS[-1]][0],234)

    def test_correction(self):
        common.check_edges(self,c.block,False)
