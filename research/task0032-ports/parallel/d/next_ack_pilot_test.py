from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from parallel.d import next_ack_pilot as p


class TestReports(TestCase):
    def test_v1(self):
        row = p.aligned()
        self.assertEqual(row['lastN63'],156068038)
        self.assertEqual(row['startN64AtLeast'],156106587)
        self.assertEqual(row['firstN64AtLeast'],156107227)
        self.assertEqual([row[k] for k in ('fromLast','fromHot','fromBed')],
                         [39189,29784,19818])

    def test_retirement(self):
        self.assertEqual(p.full_window(-1),71117)
        self.assertEqual(p.full_window(67031),4085)
        self.assertEqual(p.full_window(67032),4084)
        with self.assertRaises(ValueError):
            p.full_window(0.5)

    def test_shift(self):
        self.assertEqual(p.current_lf(1,898),931)
        self.assertEqual(p.current_lf(2,898),291)
        self.assertEqual(p.current_lf(2,898,290),1)
        self.assertEqual(p.current_lf(2,898,291),0)
        self.assertLess(p.current_lf(2,898,640),0)
        with self.assertRaises(ValueError):
            p.current_lf(2,-1)

    def test_input(self):
        with patch.object(Path,'read_bytes',return_value=b'wrong'):
            with self.assertRaises(ValueError):
                p.verify(Path('.'))
