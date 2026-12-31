from unittest import TestCase

from joint import solo_layers as layers


def z_gap():
    return dict(case='mesh-z',gap=100,
                packets=[[0,0,0]]*15+[[30,16000100,16014180]],
                retired=[[120,0,5054,194,403,53,0,0,403,410,0,-4,-7],
                         [18000000,0,5054,194,2560,843,-1,0,2560,2560,0,0,0]],
                pulses=[[t,2,True,True,0,0] for t in (220,330,440)]
                        +[[16020000,0,True,True,0,0]],
                extruder=[])


class IdleCorrection(TestCase):
    def test_idle_service(self):
        r=layers.supply(z_gap())
        self.assertEqual((r['minimumAtRetirement'],r['settledAt'],r['idleCorrection']),(0,440,3))
        self.assertLess(r['settledAt'],r['resumeAt'])

    def test_correction_missing_or_opposite(self):
        d=z_gap()
        d['pulses'][2][0]=16000101
        with self.assertRaises(ValueError):
            layers.supply(d)
        d=z_gap()
        d['pulses'][1][2]=False
        with self.assertRaises(ValueError):
            layers.supply(d)

    def test_early_xy_or_e(self):
        d=z_gap()
        d['pulses'][-1][0]=16000101
        with self.assertRaises(ValueError):
            layers.supply(d)
        d=z_gap()
        d['extruder']=[[130,1,True,22],[140,-1,True,22]]
        with self.assertRaises(ValueError):
            layers.supply(d)

    def test_buffered_pause(self):
        d=z_gap()
        d['case']='mesh-drain'
        d['packets']=[None]*24+[d['packets'][-1]]
        with self.assertRaises(ValueError):
            layers.supply(d)
        d['retired'][0][1]=1
        self.assertEqual(layers.supply(d),dict(drains=0,minimumAtRetirement=1))
