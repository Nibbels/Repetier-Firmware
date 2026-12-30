from unittest import TestCase

from joint import wait_rxfullspan as p


class FullSpan(TestCase):
    def test_owner_only(self):
        x=p.Correction(p.x,5203)
        self.assertEqual({x.name(k,d) for k in range(*x.WINDOWS[185]) for d in (0,2)},
                         {'round','zKeepNew','zKeepOld'})
        self.assertRaises(ValueError,p.Correction(p.x,5205).name,5205,0)

    def test_first(self):
        row=dict(packet=185,at=17615258,firstByte=17615602,step=5200)
        profile=dict(packets=[None]*9+[[185,5200,17630961]],curves=['narrow']*10,narrow=[])
        t,last,cal,front=p.local(row,profile,p.x,p.fg)
        self.assertEqual(cal[1][0][1]-last,808)
        self.assertRaises(AssertionError,p.local,row|dict(step=5201),profile,p.x,p.fg)

    def test_inputs(self):
        self.assertRaises(ValueError,p.turn.s.load,'FULLX',b'WAIT_RXFULLX {}\n',p.PINS['FULLX'])
