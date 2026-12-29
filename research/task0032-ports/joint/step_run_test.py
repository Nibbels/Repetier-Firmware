"""Integration boundaries of the X44 step audit."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from joint import step_run as r


class Linked(unittest.TestCase):
    def test_scope(self):
        for jobs in (-1,0,13):
            self.assertRaises(ValueError,r.compute,jobs=jobs)
        self.assertEqual(r.KEY,(0x2d216,0xe438))
        self.assertEqual(len(r.sources()),len(r.NAMES)+len(r.GEOMETRY))

    def test_profiles(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            folder = root/'research/task0044-lookahead'
            folder.mkdir(parents=True)
            data = folder/'profile_test.py'
            data.write_text('x=123')
            with patch.object(r,'FIXTURES',{'profile_test':r.p.run.digest(data)}):
                self.assertEqual(r.support(root),folder)
                data.write_text('x=321')
                self.assertRaises(ValueError,r.support,root)

    def test_pareto(self):
        before = {(1319,1070):7,(1070,1387):3,(986,1219):8}
        after = {(1314,1066):3,(1066,1383):3}
        self.assertTrue(r.f.dominates(before,after))
        self.assertEqual(r.curve(after),[[1,1384],[1067,1067],[1315,1]])
        after[1314,1066] |= 8
        self.assertFalse(r.f.dominates(before,after))


if __name__=='__main__':
    unittest.main()
