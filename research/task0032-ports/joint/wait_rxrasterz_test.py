from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxrasterz as g


class RasterZ(TestCase):
    def test_ring(self):
        slots = [g.slot(i) for i in range(16,53)]
        self.assertEqual(len(set(slots)),37)
        self.assertEqual(g.slot(17),0x11f9)
        self.assertEqual(g.slot(34)-g.slot(35),39*65)
        for n in (15,53,35.0,False):
            self.assertRaises(ValueError,g.slot,n)
        for m in (bytes(8704),bytes(8703)):
            self.assertRaises(ValueError,g.checked,m)

    def test_descriptors(self):
        self.assertEqual(g.plan(17),dict(first=1434,last=1463,dx=30,de=4,vmax=3402,
            start=3036,end=3402,advance=152,exitEnergy=11573604,gain=14171340,
            ceiling=3402**2,stable=True))
        self.assertEqual((g.plan(18)['last'],g.plan(19)['last']),(1494,1524))
        for n in (15,52,16.0,False):
            self.assertRaises(ValueError,g.plan,n)
        for n in range(16,51):
            a,b = g.plan(n),g.plan(n+1)
            self.assertEqual(a['last']+1,b['first'])
            self.assertEqual(a['gain'],457140*b['dx'])
        self.assertEqual([n for n in range(16,52) if g.plan(n)['exitEnergy']<g.ceiling(n)],
                         [29,36,43,48,49,50,51])
        self.assertTrue(g.plan(43)['stable'])
        self.assertEqual(g.plan(47)['exitEnergy'],7673**2)
        self.assertFalse(g.plan(48)['stable'])

    def test_geometry(self):
        self.assertEqual(g.geometry(),dict(lastPublished=52,lastFull=101,
                                          lastZero=2665,firstNonzero=2666))
        with patch.object(g.z.job.local,'targets',return_value=(-1,0)):
            self.assertRaises(AssertionError,g.geometry)
        with patch.object(g.z.job,'heights',return_value=[0]*2637):
            self.assertRaises(AssertionError,g.geometry)
        self.assertRaises(ValueError,g.initial,())
