"""Small independent checks on the hypothetical savings sweep."""
import unittest

import solo_auto_cost as cost


class SweepTest(unittest.TestCase):
    def test_minimum(self):
        for limit in (0,1,5,100):
            for minimum in range(limit+2):
                result = cost.threshold(lambda cut: 8 if cut < minimum else 0, limit)
                self.assertEqual(result, minimum if minimum <= limit else None)

    def test_reti(self):
        paths = {0:7,1:11,2:20}
        self.assertEqual(cost.endings(paths,4), {0:5,1:7,2:16})
        self.assertEqual(cost.endings(paths,20), {0:5,1:6,2:7})
        self.assertEqual(cost.endings(paths,0), paths)

    def test_scope(self):
        self.assertEqual(cost.transition(0xec26,0x92aa),'wait')
        self.assertEqual(cost.transition(0xe7a8,0x92aa),'retry')
        self.assertEqual(cost.transition(0xe7f6,0xe40c),'zero')
        self.assertIsNone(cost.transition(0xe7f6,0x92aa))


if __name__ == '__main__':
    unittest.main()
