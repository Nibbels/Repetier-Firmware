"""Verify the composition without firmware archives. Full recomputation in x_pair."""
import unittest
from parallel.d import x_pair as p, x_wire, x_gap


class PairTests(unittest.TestCase):
    def setUp(self):
        self.row=dict(motion=dict(tail=[501]),work=x_wire.PRICES,
                      paths={n:dict(slots=s) for n,s in
                             [('wide',x_gap.WIDE),('line',x_gap.REGULAR),
                              ('noZStep',(202,203,204,381,486))]})
        self.services=dict(tx=84,rx=(82,33),rxPublish=82,ovf=85,pwmMin=232,
                           compa=dict(tails=[47,48,48],minimum=121,maxima={'pulse':231}))
        self.heat=dict(heat=dict(grant=862),b=dict(minimum=232,maximum=1402))

    def test_pair(self):
        x=p.combine(self.row,self.services,self.heat,262)
        self.assertEqual(x['wireAt6698'],[[809,251,-307],[1489,931,373],[930,372,-186]])
        self.assertEqual([r['reti'][1] for r in x['gap'].values()],[4084,3876,3846])

    def test_changed_costs(self):
        with self.assertRaises(AssertionError):
            p.combine(self.row,self.services,self.heat,230)
        self.services['compa']['tails'][0]=74
        with self.assertRaisesRegex(ValueError,'second autonomous'):
            p.combine(self.row,self.services,self.heat,262)

    def test_lower_bound(self):
        for key in ('base','extra','lead'):
            for n in range(3,24):
                price=self.row['work']['productive'][key]
                self.assertEqual(p.wire(6698,price,82,232,n),
                                 [x_wire.bound(n,m,kind=key)['through'] for m in (3,2,1)])
        for kw in (dict(n=2),dict(pwm=4096),dict(price=0)):
            case=dict(fg=6698,price=901,rx=82,pwm=232,n=16)
            with self.assertRaises(ValueError):
                p.wire(**(case|kw))
