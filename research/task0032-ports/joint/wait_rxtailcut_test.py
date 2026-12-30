from unittest import TestCase

from joint import wait_rxtailcut as c


class TailCut(TestCase):
    def test_calendar(self):
        self.assertEqual(tuple(c.grid.TIMES),c.FIRST)
        self.assertEqual(set(c.PINS),set(c.CUTS)|set(c.HEADS)|set(c.EXTRA))
        for i,at in enumerate(c.CUTS):
            packet,step,t,b,o,*_ = c.CLOCKS[at]
            self.assertEqual((packet,step),(139+i,c.STEPS[i]))
            self.assertLess(at,min(c.FIRST[i],t,b,o))
            self.assertEqual(c.motion.trajectory(packet)['first'],step+1)
            self.assertEqual(c.motion.position(packet,step),c.turn.settled(step,-1-int(i>=17),-1))
        self.assertEqual([c.CLOCKS[at][:2] for at in c.EXTRA],[(139,4093),(140,4123),(153,4386)])
        self.assertGreater(c.EXTRA[1],c.CLOCKS[c.EXTRA[1]][3])
        self.assertRaises(ValueError,c.verify,{'at':c.HEADS[0]},{})
        self.assertRaises(ValueError,c.table,bytes(8736),c.motion,c.prior)

    def test_correction(self):
        offset = c.p.C
        pulses = [[offset+14566003,2,False,True,0x311ea,143],
                  [offset+14566087,2,False,False,0x3129a,143]]
        timer = [offset+t for t in (14565089,14565089,14567087)]
        data = dict(pulses=pulses,rows={'17':[timer]})
        limits = c.motion.AT,c.FIRST[-1]+c.turn.TAIL,(14565089,14565089,14567087,14566003,143)
        hit = c.correction(data,*limits)
        self.assertEqual(hit['down']-hit['up'],84)
        self.assertLess(c.FIRST[16]+c.turn.TAIL,hit['flag'])
        self.assertLess(hit['end'],c.CUTS[17])
        self.assertRaises(ValueError,c.correction,data|dict(rows={'17':[]}),*limits)
        self.assertRaises(ValueError,c.correction,data|dict(pulses=pulses[::-1]),*limits)
        pulses[0][2] = True
        self.assertRaises(ValueError,c.correction,data,*limits)
