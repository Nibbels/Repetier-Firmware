from unittest import TestCase

from joint import wait_rxrunfg as fg, wait_rxfullfg_test as common


class RunForeground(TestCase):
    def test_curves(self):
        common.check_curves(self,fg.cut.block,['bedOff']+['narrow']*15)

    def test_intervals(self):
        self.assertEqual(fg.window(fg.AT,fg.AT),0)
        self.assertRaises(ValueError,fg.window,fg.AT-1,fg.AT)
        self.assertRaises(ValueError,fg.window,fg.END,fg.END+1)
        self.assertRaises(ValueError,fg.window,fg.AT,fg.END)
