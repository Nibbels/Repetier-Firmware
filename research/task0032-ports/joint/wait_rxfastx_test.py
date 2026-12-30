from math import isqrt
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxfastx as x


class FastX(TestCase):
    def test_motion(self):
        plan=x.trajectory()
        self.assertEqual(plan['entry'],[5048,6260,7305,8190])
        self.assertEqual(plan['period'],[3156,2549,2186,1951])
        self.assertEqual(plan['firstReuse'],1795)
        self.assertEqual(x.energy(1799),8875**2)
        for k in range(1677,1799):
            denom=isqrt(x.energy(k))+isqrt(x.energy(k+1))
            self.assertLess((x.period(k)-1)*denom,32000000)
            self.assertGreaterEqual(x.period(k)*denom,32000000)
        for k in (1676,1799,1768.0,True):
            self.assertRaises(ValueError,x.period,k)

    def test_names(self):
        self.assertEqual(x.kinds(1708),['baseNew','baseOld'])
        self.assertEqual(x.kinds(1716),['plain'])
        self.assertEqual(x.kinds(1754),['leadNew','leadOld'])
        self.assertEqual(x.kinds(1759),['baseNew','baseOld'])
        self.assertEqual(x.kinds(1739),['bothNew','bothOld'])
        self.assertEqual(x.name(1779,0,True),'leadHeld')
        self.assertEqual(x.name(1693,255,True),'baseHeld')
        self.assertRaises(ValueError,x.name,1739,2,True)
        self.assertRaises(ValueError,x.name,1680,-1)
        self.assertEqual({q for i in range(1677,1799) for q in x.kinds(i)},set(x.NAMES))

    def test_double(self):
        paths={k:dict(toAdvance=364) for k in ('bothOld','bothNew')}
        service=dict(compb=1740,overflow=1999)
        self.assertEqual(x.double(paths,service,498,85),dict(cap=2356,work=2340,own=364))
        paths['bothOld']['toAdvance']+=16
        self.assertRaises(ValueError,x.double,paths,service,498,85)

    def test_group_gap(self):
        self.assertEqual(x.separation(1275),
                         dict(single=5452,nearest=9740,double=11818,nearestDouble=17108))
        old=x.CARRY.copy()
        del old[1779]
        with patch.object(x,'CARRY',old):
            self.assertRaises(ValueError,x.separation,1275)
