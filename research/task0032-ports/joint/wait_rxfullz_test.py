from unittest import TestCase

from joint import wait_rxfullz as p


class FullHeight(TestCase):
    def test_levels(self):
        heights=p.levels()
        self.assertEqual([heights[z] for z in range(-4,-9,-1)],[5181,5562,5943,6324,6705])

    def test_phase(self):
        raw=bytearray(8736)
        raw[0x487]=1
        for k,span in ((31187,63),(31500,62)):
            t=p.date(k)
            raw[0x4fc]=1
            raw[0x4fd]=int(span==63)
            raw[512]=span
            self.assertEqual(p.phase(raw,t,k,1),[span,int(span==63)])
            self.assertRaises(ValueError,p.phase,raw,t,k,0)
            self.assertRaises(ValueError,p.phase,raw,t+4096,k,1)
            self.assertRaises(ValueError,p.phase,raw,t+4096*span,k,1)

    def test_owner(self):
        a=dict(step=5202,z=[253,256,0,-3,-3],at=17623682,nextT=17626011,zClock=1485958)
        b=dict(step=5203,z=[252,256,0,-4,-4],at=17628506,last17=[17626011,17626153,17628504],
               zClock=4294965607)
        pulse=dict(flag=17626011,selected=17626153,up=17627674,down=17627758,end=17628504)
        self.assertEqual(p.bracket([a,b],pulse,5203,-3),[a['at'],b['at']])
        for change in (dict(z=[253,256,0,-4,-3]),dict(nextT=17626010),dict(zClock=51016)):
            self.assertRaises(ValueError,p.bracket,[a|change,b],pulse,5203,-3)
        self.assertRaises(ValueError,p.bracket,[a,b|dict(zClock=1)],pulse,5203,-3)
