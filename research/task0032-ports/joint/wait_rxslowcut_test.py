from unittest import TestCase

from joint import wait_rxslowcut as c


class SlowCut(TestCase):
    def test_calendar(self):
        self.assertEqual(tuple(c.grid.TIMES),c.FIRST)
        self.assertEqual(set(c.PINS),set(c.CUTS)|set(c.HEADS)|set(c.EXTRA))
        for i,at in enumerate(c.CUTS):
            packet,step,t,b,o,*_ = c.CLOCKS[at]
            self.assertEqual((packet,step),(123+i,c.STEPS[i]))
            self.assertLess(at,min(c.FIRST[i],t,b,o))
        self.assertEqual([c.CLOCKS[at][:2] for at in c.EXTRA],[(128,3796),(129,3818),(134,3959)])
        self.assertEqual(c.CLOCKS[c.EXTRA[0]][3]-c.EXTRA[0],1)
        self.assertGreater(c.EXTRA[2],c.CLOCKS[c.EXTRA[2]][3])
        self.assertRaises(ValueError,c.verify,{'at':c.HEADS[0]},{})
        self.assertRaises(ValueError,c.table,bytes(8736))

    def test_correction(self):
        offset = c.p.C
        pulses = [[offset+13084461,2,False,True,0x311ea,125],
                  [offset+13084545,2,False,False,0x3129a,125]]
        timer = [offset+t for t in (13083174,13083202,13085209)]
        data = dict(pulses=pulses,rows={'17':[timer]})
        limits = c.motion.AT,c.FIRST[-1]+c.prior.TAIL
        hit = c.correction(data,*limits)
        self.assertEqual(hit['down']-hit['up'],84)
        self.assertLess(c.FIRST[-2]+c.prior.TAIL,hit['flag'])
        self.assertLess(hit['end'],c.CUTS[-1])
        for edges in (pulses[:1],pulses[::-1],pulses+pulses):
            self.assertRaises(ValueError,c.correction,data|dict(pulses=edges),*limits)
        self.assertRaises(ValueError,c.correction,data|dict(rows={'17':[]}),*limits)
        pulses[0][2] = True
        self.assertRaises(ValueError,c.correction,data,*limits)

    def test_motion(self):
        for i,step in enumerate(c.STEPS,123):
            shape = c.motion.trajectory(i)
            self.assertEqual(step+1,shape['first'])
            self.assertEqual(c.motion.position(i,step),c.prior.settled(step,-int(i==138)))
