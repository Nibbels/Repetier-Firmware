"""Sharp boundaries for useful pre-service classes."""
import unittest
from parallel.d import x_prior as p, x_wire


class TestPrior(unittest.TestCase):
    def setUp(self):
        pair=dict(work=x_wire.PRICES,
                  services=dict(compa=dict(minimum=121),rxPublish=82,pwmMin=232))
        self.rows=p.costs(pair,1006,285,74)

    def test_deadlines(self):
        self.assertEqual(p.earlier(3001,3001,680,1006),
                         dict(one=4011,two=6336,sticky=5017,clamped=5181,nominal=6336))
        self.assertEqual(p.earlier(5693,3001,285,1006)['one'],6703)
        self.assertEqual(p.earlier(5694,3001,285,1006)['one'],6704)
        self.assertEqual(p.earlier(3001,3369,680,1006)['two'],6704)
        self.assertEqual(p.earlier(3001,3001,285,1006)['two'],6731)

    def test_supported_classes(self):
        self.assertEqual([r['phaseAt6704'][2] for r in self.rows.values()],
                         [105,650,379,648,664,1059])
        self.assertEqual(self.rows['two']['minimum'],[6337,6337,6680])
        self.assertEqual(self.rows['regularA']['phaseAt6704'][1],663)

    def test_tight_cost(self):
        self.assertEqual(p.x_pair.wire(6680,901+680+285,82,232)[2],640)
        self.assertEqual(p.x_pair.wire(6679,901+680+285,82,232)[2],639)
        for price in (285+8*74,680+121+74):
            self.assertLess(p.x_pair.wire(6704,901+price,82,232)[2],640)
        with self.assertRaises(ValueError):
            p.earlier(0,3001,680,1006)
