from unittest import TestCase

from joint import wait_rxpostpulse as p


PATH = dict(minimum=241,read=[527,581],arm=[553,607],minAfterRead=898,
            old=[240,242,244,349,406,408],fresh=[170,171,172,349,406,408],
            ret=[215,217,218,219,220,221])


class PostPulse(TestCase):
    def test_interior(self):
        r = p.interior(PATH)
        self.assertEqual((r['entryMargin'],r['exitMargin']),(119,239))
        self.assertEqual(r['remaining'],460)
        self.assertEqual(p.interior(PATH|dict(minAfterRead=660))['exitMargin'],1)
        for change in (dict(minAfterRead=659),dict(arm=[553,720]),dict(minimum=5),
                       dict(fresh=PATH['fresh'][:5]),dict(read=[408,581])):
            self.assertRaises(ValueError,p.interior,PATH|change)

    def test_adc(self):
        base = p.inside({'charged':PATH})
        self.assertEqual([p.price(i,base,231,495,575) for i in range(3)],[1272,1411,1495])
        self.assertEqual(p.price(0,base,231,498,582),1279)
        self.assertEqual(p.price(0,base,231,498,583),1280)
        self.assertRaises(ValueError,p.inside,{})

    def test_counts(self):
        for k,fee,one,two in ((3,231,495,575),(False,231,495,575),(0,100,495,575),(0,0,500,499)):
            self.assertRaises(ValueError,p.price,k,PATH['old'],fee,one,two)
        for key,pin in p.PINS.items():
            self.assertRaises(ValueError,p.s.load,key,b'{}\n',pin)
