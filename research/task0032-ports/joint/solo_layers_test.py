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
        self.assertEqual((r['minimumAtRetirement'],r['settledAt'],r['correctionSteps']),(0,440,3))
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

    def test_receiving_while_pending(self):
        d=z_gap()
        resume=100+852*16000
        d['case']='mesh-overlap'
        d['packets']=[[15+i,0,50] for i in range(15)]+[
            [30,resume,resume+14080],[31,resume+14080,resume+28160]]
        d['reads']=[[resume+640,resume+700,12]]
        for r in d['pulses'][:3]:
            r[0]+=resume+19000
        r=layers.supply(d)
        self.assertEqual((r['linesAtZ'],r['readsOpen']),([31,31,31],1))
        # A small asynchronous correction may finish during XY motion.
        d['pulses'].insert(2,[resume+19350,0,True,True,0,0])
        r=layers.supply(d)
        self.assertEqual((r['xBeforeSettled'],r['zOutstandingAtX']),(1,1))
        d['extruder']=[[resume+19360,1,True,1]]
        with self.assertRaisesRegex(ValueError,'restart'):
            layers.supply(d)
        d['extruder']=[]
        d['reads']=[]
        with self.assertRaisesRegex(ValueError,'overlap'):
            layers.supply(d)

    def test_buffered_pause(self):
        d=z_gap()
        d['case']='mesh-drain'
        d['packets']=[None]*24+[d['packets'][-1]]
        with self.assertRaises(ValueError):
            layers.supply(d)
        d['retired'][0][1]=1
        self.assertEqual(layers.supply(d),dict(drains=0,minimumAtRetirement=1))
