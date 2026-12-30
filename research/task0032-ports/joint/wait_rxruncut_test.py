from unittest import TestCase

from joint import wait_rxruncut as c, wait_rxfullcut_test as common


class RunCut(TestCase):
    def test_calendar(self):
        common.check_entries(self,c.block)
        self.assertEqual(c.block.initial,203)
        self.assertEqual(c.CLOCKS[c.CUTS[-1]][0],218)

    def test_correction(self):
        common.check_edges(self,c.block,True)
        self.assertEqual([x[1] for x in c.EXTRA.values()],[6002,6003,6004])
