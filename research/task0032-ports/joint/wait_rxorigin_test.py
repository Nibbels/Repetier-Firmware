import unittest
from unittest.mock import patch

from joint import wait_rxorigin as origin


class Origin(unittest.TestCase):
    def test_credit(self):
        self.assertEqual(origin.windows(12,0),(34835,34866))
        self.assertEqual(origin.windows(12,1),(36520,36551))
        self.assertEqual(origin.windows(13,0),origin.windows(12,4))
        for l,m in ((11,0),(16,0),(12,-1),(12,8),(12,False)):
            self.assertRaises(ValueError,origin.windows,l,m)

    def test_timing(self):
        self.assertEqual(origin.floors(),34866)
        for key,value in (('S',36520),('FIRST',34833),('F11',33000)):
            with patch.object(origin,key,value):
                self.assertRaises(AssertionError,origin.floors)
