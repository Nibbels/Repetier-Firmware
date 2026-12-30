from unittest import TestCase

from joint import wait_rxfullcut as c


def check_entries(test,b):
    test.assertEqual(tuple(b.grid.TIMES),b.first)
    test.assertEqual(set(b.pins),set(b.cuts)|set(b.heads)|set(b.extra))
    for k,at in enumerate(b.cuts):
        packet,step,t,x,o,*_ = b.clocks[at]
        test.assertEqual((packet,step),(b.initial+k,b.steps[k]))
        test.assertLess(at,min(b.first[k],t,x,o))
        test.assertEqual(b.motion.trajectory(packet)['first'],step+1)
        test.assertEqual(b.motion.position(packet,step),
                         c.turn.settled(step,b.origin-int(packet>=b.change),b.origin))
    test.assertRaises(ValueError,b.verify,{'at':b.heads[0]},{})
    test.assertRaises(ValueError,c.tail.table,bytes(8736),b.motion,b.previous)
    for t in b.extra:
        test.assertRaises(ValueError,b.inside,dict(at=t),bytes(8736))


def check_edges(test,b,inside):
    flag,start,end,up,command = b.pulse
    offset = c.p.C
    pulses = [[offset+up,2,False,True,0x311ea,command],
              [offset+up+84,2,False,False,0x3129a,command]]
    timer = [offset+t for t in (flag,start,end)]
    data = dict(pulses=pulses,rows={'17':[timer]})
    limits = b.motion.AT,b.first[-1]+c.turn.TAIL,b.pulse
    hit = c.tail.correction(data,*limits)
    i = b.position(b.change)
    test.assertLess(hit['end'],b.cuts[i])
    test.assertLess(b.cuts[i-1],hit['flag'])
    test.assertEqual(hit['end']<b.first[i-1]+c.turn.TAIL,inside)
    test.assertRaises(ValueError,c.tail.correction,data|dict(pulses=pulses[:1]),*limits)


class FullCut(TestCase):
    def test_calendar(self):
        check_entries(self,c.block)

    def test_correction(self):
        check_edges(self,c.block,True)
        self.assertEqual([x[1] for x in c.EXTRA.values()],[5201,5202,5203,5204])
        self.assertEqual(c.EXTRA[17628506][2:4],(3828,3829))
