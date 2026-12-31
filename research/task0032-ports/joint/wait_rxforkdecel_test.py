from unittest import TestCase

from joint import wait_rxforkdecel as d


class ForkDecel(TestCase):
    def test_change_in_flight(self):
        rows=[d.step(258,x) for x in range(8148,8153)]
        self.assertEqual([r['braking'] for r in rows],[0,0,0,1,1])
        self.assertEqual([r['period'] for r in rows],[2632,2632,2632,2640,2657])
        self.assertEqual([r['x'] for r in rows if len(r['kinds'])==2],[8149])
        self.assertEqual(rows[3]['energy'],36528265)

    def test_rounding(self):
        rows=[d.step(262,x) for x in range(8243,8248)]
        self.assertEqual([r['period'] for r in rows],[3134,3162,3190,3219,3250])
        self.assertTrue(all(r['kinds']==['brake'] and r['completed']*147//65536==11 for r in rows))
        self.assertEqual(rows[-1]['energy'],24027316)

    def test_previous_rate(self):
        self.assertEqual(d.isqrt(d.energy(262,8242)),5173)
        self.assertEqual(d.isqrt(d.energy(262,8243)),5129)

    def test_no_extension(self):
        for n,x in ((258,8153),(262,8248),(258,8147),(262,8242)):
            self.assertRaises(ValueError,d.step,n,x)
        self.assertRaises(ValueError,d.energy,258,8148.0)
