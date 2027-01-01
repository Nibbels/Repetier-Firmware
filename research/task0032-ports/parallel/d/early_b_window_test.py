from unittest import TestCase
from parallel.d.early_b_window import check, fourth, window


class EarlyCompB(TestCase):
    def test_strict(self):
        for row in check()['upper'] + check()['prepared']:
            first = row['strictFrom']
            self.assertLess(row['read'], first+1280)
            if first > 1:
                self.assertEqual(row['read'], first-1+1280)

    def test_equal_edge(self):
        for row in check()['prepared']:
            for order in (True, False):
                for x in range(1, 86):
                    for gap in range(42):
                        observed = fourth(row['read'], x, gap, order)
                        expected = x+gap <= row['lossThrough']+int(order)
                        self.assertEqual(observed, expected)

    def test_shorter_service(self):
        self.assertEqual(window(595,381,264)['strictFrom'], 1)
        self.assertEqual(window(595,392,259)['strictFrom'], 2)
        self.assertRaises(ValueError, window,595,392,0)
        self.assertRaises(ValueError, fourth,1341,0,0,True)
