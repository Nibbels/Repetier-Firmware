import unittest
from unittest.mock import patch

from joint import wait_rxflank as proof


class Flank(unittest.TestCase):
    def setUp(self):
        self.rows = dict(idle=dict(ret=[601,602,603],fresh=[170,171,172],
                                  old=[393,394,455],minimum=10),
                         resume=dict(ret=[497,498,499],fresh=[202,203,204],
                                    old=[433,434,435],minimum=10))

    def test_positions(self):
        line = proof.ages(self.rows)
        self.assertEqual(line['bounds'],[1134,1268])
        self.assertEqual((line['prior'],line['at56']),(35167,811))
        self.assertEqual(line['at58']['publication'],dict(idle=1181,resume=1248))
        self.assertEqual(line['at58']['overflow'],dict(idle=1200,resume=1268))

    def test_mixed_origin(self):
        for delta,jobs in ((-303,(493,)),(-239,(80,493)),(-303,(80,517))):
            self.assertRaises(ValueError,proof.carry,delta,jobs,**self.rows)

    def test_lost_opening(self):
        self.rows['idle']['minimum'] = 2
        self.assertRaises(AssertionError,proof.ages,self.rows)

    def test_wrong_successor(self):
        self.rows['idle']['fresh'] = self.rows['resume']['fresh']
        self.assertGreater(proof.carry(-303,(80,493),**self.rows)['resume'],1279)
        self.assertRaises(AssertionError,proof.ages,self.rows)

    def test_stale_price(self):
        with patch.object(proof.pair.publish,'QUIET',(517,)*10):
            self.assertRaises(AssertionError,proof.calendar)
