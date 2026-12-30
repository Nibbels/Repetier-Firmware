from unittest import TestCase

from joint import wait_rxflowfg as fg, wait_rxfullfg_test as common


class FlowForeground(TestCase):
    def test_curves(self):
        common.check_curves(self,fg.cut.block, ['narrow']*16)

    def test_intervals(self):
        self.assertEqual(fg.window(fg.AT,fg.AT),0)
        self.assertRaises(ValueError,fg.window,fg.AT-1,fg.AT)
        self.assertRaises(ValueError,fg.window,fg.END,fg.END+1)
