from unittest import TestCase

from joint import wait_rxforkidlepeak as p


class ForkIdlePeak(TestCase):
    def test_double(self):
        a,b=p.step(16),p.step(17)
        self.assertEqual((a['lead'],a['phase'],b['lead'],b['phase']),(6,29,6,25))
        self.assertEqual(a['kinds'],['bothOld','bothNew'])
        self.assertEqual(b['kinds'],['plain'])
        self.assertEqual((a['period'],b['period']),(5828,5659))

    def test_boundary(self):
        cells=[p.step(k) for k in range(27,30)]
        self.assertEqual([r['period'] for r in cells],[5269,5269,5281])
        self.assertEqual([r['brake'] for r in cells],[False,False,True])
        self.assertEqual([r['after'] for r in cells],[3037**2,3037**2,2947**2+457140])

    def test_division(self):
        for k in (16,17,27,28,29):
            row=p.step(k)
            denom=row['rate']+p.isqrt(row['after'])
            self.assertLess((row['period']-1)*denom,32000000)
            self.assertGreaterEqual(row['period']*denom,32000000)

    def test_scope(self):
        for k in (15,18,26,30,True):
            self.assertRaises(ValueError,p.step,k)
        self.assertRaises(ValueError,p.energy,31)
        self.assertRaises(ValueError,p.path,None,'reuse',None,None,None)
        self.assertRaises(ValueError,p.initial,dict(memory='0'*64),bytes(8736),256)
