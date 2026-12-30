from unittest import TestCase

from joint import wait_rxcruisea as a


class CruiseA(TestCase):
    def paths(self):
        paths = {key:dict(anchor=[575,629]) for key in ('long','short')}
        for suffix in ('Long','Short'):
            for name,start in (('old',687),('new',705)):
                paths[name+suffix] = dict(anchor=[start,start+58],read=[527,577])
        return paths

    def test_tick_walk(self):
        def hit(t,d):
            while True:
                t += 1
                if (t-666)%64==0:
                    if d==0:
                        return t
                    d -= 1
        for distance in (0,1,2,3,255):
            for at in range(6000,6064):
                first = hit(at,min(distance,2))
                enabled = at+(8 if distance<2 else 26)
                pulse = max(first,enabled)+1599
                second = hit(pulse+184,37)
                self.assertEqual(a.chain(at,distance,1599),
                                 (pulse+115-at,pulse+231-at,second-at,second+1599+145-at))

    def test_strict_clear(self):
        paths = self.paths()
        bound = a.compare(paths,1599)
        self.assertEqual([r['margin'] for r in bound.values()],[139,75,29])
        self.assertEqual(bound['2']['earliest'],[1196,2839,4482,6125])
        self.assertEqual(bound['2']['cycles'],[1906,2022,4352,6096])
        # Moving just the short path to equality must invalidate the result.
        paths['newShort']['anchor'][0] -= 28
        self.assertEqual(a.compare(paths,1599)['2']['margin'],1)
        paths['newShort']['anchor'][0] -= 1
        self.assertRaises(ValueError,a.compare,paths,1599)

    def test_tied_read(self):
        # The pulse service's IN now ends on a tick. The second flag
        # moves by a full tick, not by the one cycle of extra response.
        paths = self.paths()
        self.assertEqual(a.compare(paths,1607)['2']['cycles'][-1],6104)
        self.assertEqual(a.limits(1608)['2'][-1],6169)
        self.assertRaises(ValueError,a.compare,paths,1608)

    def test_inputs(self):
        for args in ((1.0,0,1),(0,-1,1),(0,256,1),(0,1,-1),(0,1,True),(0,1,3964)):
            self.assertRaises(ValueError,a.chain,*args)
        for name,pin in a.PINS.items():
            self.assertRaises(ValueError,a.service.s.load,name,b'{}\n',pin)
