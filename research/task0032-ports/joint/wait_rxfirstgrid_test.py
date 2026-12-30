from unittest import TestCase

from joint import wait_rxfirstgrid as grid


class FirstGrid(TestCase):
    def test_inclusion(self):
        self.assertTrue(grid.same(27136,27008))
        self.assertTrue(grid.same(27136,27040))
        self.assertFalse(grid.same(27040,27008))
        self.assertFalse(grid.same(27136,27072))
        self.assertTrue(grid.same(27168,27072))
        self.assertTrue(grid.same(27137,27009))
        self.assertTrue(grid.same(27144,27105))

    def test_calendar(self):
        b,o = grid.coverage()
        self.assertEqual((len(b),len(o)),(58,14))
        self.assertEqual(b[-1],(27174,1172186,339))
        self.assertIn((7417,1082010,85),o)
        self.assertEqual(grid.inherited(27136),493)
        self.assertEqual(grid.inherited(27144),276)

    def test_scope(self):
        for n in (27002,27175,27136.0,True):
            self.assertRaises(ValueError,grid.signature,n)
