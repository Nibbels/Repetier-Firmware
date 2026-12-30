from unittest import TestCase

from joint import wait_rxnexttailcut as c


class NextTailCut(TestCase):
    def test_calendar(self):
        self.assertEqual(tuple(c.grid.TIMES),c.FIRST)
        self.assertEqual(set(c.PINS),set(c.CUTS)|set(c.HEADS))
        for i,at in enumerate(c.CUTS):
            packet,step,t,b,o,*_ = c.CLOCKS[at]
            self.assertEqual((packet,step),(159+i,c.STEPS[i]))
            self.assertLess(at,min(c.FIRST[i],t,b,o))
            self.assertEqual(c.motion.trajectory(packet)['first'],step+1)
            self.assertEqual(c.motion.position(packet,step),c.turn.settled(step,-2-int(i>=14),-2))
        self.assertEqual(c.CLOCKS[c.CUTS[9]][3]-4096,c.date(30694))
        self.assertRaises(ValueError,c.verify,{'at':c.HEADS[0]},{})
        self.assertRaises(ValueError,c.prior.table,bytes(8736),c.motion,c.prior)

    def test_correction(self):
        offset = c.p.C
        pulses = [[offset+16135780,2,False,True,0x311ea,160],
                  [offset+16135864,2,False,False,0x3129a,160]]
        timer = [offset+t for t in (16134533,16134533,16137083)]
        data = dict(pulses=pulses,rows={'17':[timer]})
        limits = c.motion.AT,c.FIRST[-1]+c.turn.TAIL,(16134533,16134533,16137083,16135780,160)
        hit = c.prior.correction(data,*limits)
        self.assertLess(c.FIRST[13]+c.turn.TAIL,hit['flag'])
        self.assertLess(hit['end'],c.CUTS[14])
        self.assertRaises(ValueError,c.prior.correction,data|dict(pulses=pulses[:1]),*limits)
