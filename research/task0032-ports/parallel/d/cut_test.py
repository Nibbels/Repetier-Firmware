"""Full phase control plus strict timing, residual and sign boundaries."""
from unittest import TestCase
from parallel.d import cut, first_e


def sample(**replace):
    return cut.assess(**(dict(wrap=4233,n=33631,tc=1529,z=3002,rest=0,x=52,
                              no_publication=True,miss=2)|replace))


class Cut(TestCase):
    def test_equalities(self):
        r = sample()
        self.assertEqual((r['nextB'],r['bCost'],r['readBy'],r['gapBy']),(201,333,1331,1548))
        self.assertTrue(r['strict'])
        self.assertFalse(sample(x=51)['strict'])
        self.assertTrue(sample(x=20)['model'])
        self.assertFalse(sample(x=19)['model'])
        self.assertFalse(sample(z=3003)['strict'])
        self.assertFalse(sample(tc=1530)['strict'])
        self.assertFalse(sample(tc=2500)['model'])

    def test_activation(self):
        self.assertTrue(sample(rest=36,tc=1348)['strict'])
        self.assertFalse(sample(rest=36,tc=1349)['strict'])
        self.assertTrue(sample(rest=40,tc=1457)['strict'])
        self.assertFalse(sample(rest=40,tc=1458)['strict'])
        self.assertTrue(sample(rest=36,kind='extra',tc=1426)['strict'])
        self.assertFalse(sample(rest=36,kind='extra',tc=1427)['strict'])

    def test_origin(self):
        for changed in [dict(n=33632),dict(x=0),dict(miss=3),dict(rest=1),
                        dict(no_publication=False),dict(tc=-1),dict(z=65536),dict(x=85)]:
            self.assertRaises(ValueError,sample,**changed)

    def test_all_phases(self):
        total = 0
        for wrap,b,row in first_e.geometry():
            r = sample(wrap=wrap,n=4+row,tc=1464,x=1,no_publication=False,miss=0)
            self.assertEqual(r['until'],1532)
            self.assertEqual(r['nextB'],b)
            if r['strict']:
                self.assertIn('gapBy',r)
                self.assertLessEqual(r['readBy'],1280)
                total += 1
        self.assertEqual(total,12132)
