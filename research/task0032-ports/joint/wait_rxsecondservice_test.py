from unittest import TestCase

from joint import wait_rxsecondservice as p


class SecondService(TestCase):
    def test_strict_carry(self):
        self.assertEqual(p.responses([777,779,887]),dict(compa=1599,compb=1917,overflow=2109))
        # B + O may reach 4095 but not 4096. O + A must stay below 2470.
        p.responses([777,848,887])
        self.assertRaises(ValueError,p.responses,[777,849,887])
        p.responses([777,700,1016])
        self.assertRaises(ValueError,p.responses,[777,700,1017])

    def test_prefix(self):
        self.assertEqual(p.service(2142,7400,False),7056)
        self.assertEqual(p.service(2142,9800,True),9451)
        self.assertRaises(ValueError,p.service,2142,7400,True)
        self.assertRaises(ValueError,p.service,2491,9800,True)
        self.assertRaises(ValueError,p.service,2142,9800,1)

    def test_all_phases(self):
        # Independent tick walk. First flag one tick after the equality,
        # later ones after 37 or 41 more increments from the read.
        def flag(t,d):
            while True:
                t += 1
                if (t-666)%64==0:
                    if not d:
                        return t
                    d -= 1
        for d in (0,1,2,37,255):
            for start in range(6000,6064):
                t = max(flag(start,d if d<2 else 37),start+(8 if d<2 else 46))+1599
                if d<2:
                    t = flag(t+110,37)+1599
                a = flag(t+133,41)+1599
                b = flag(a+184,37)+1599
                off = flag(b+184,37)+1599
                self.assertEqual(p.chain(start,d,1599),(a+115-start,b+115-start,off+145-start))

    def test_worst_case(self):
        self.assertEqual(p.envelope(1599),{'0':[10290,14450,18640],
            '1':[10354,14514,18704],'37':[8562,12722,16912]})
        self.assertRaises(ValueError,p.chain,6000,2,3964)
        self.assertRaises(ValueError,p.chain,6000,256,50)
        self.assertRaises(ValueError,p.prices,b'{}\n')
        for name,pin in p.PINS.items():
            self.assertRaises(ValueError,p.s.load,name,b'{}\n',pin)
