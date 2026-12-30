import struct
from unittest import TestCase

from joint import wait_rxturnx as x


def raw(n,left=None):
    a=x.plan(n)
    data=bytearray(65)
    data[:4]=bytes((207,0,0,159))
    struct.pack_into('<IIII',data,4,a['dx'],0,0,a['de'])
    struct.pack_into('<IIIHHHHIB',data,40,a['exitEnergy'],a['gain'],228570,
                     a['vmax'],a['start'],a['end'],a['advance'],
                     left if left is not None else a['dx'],0)
    return data


def sample(packet):
    row=x.initial(packet,x.WINDOWS[packet][0]-1,28)
    n=row['n']
    return row|dict(descriptorNow=raw(n,row['remaining']).hex(),successor=raw(n+1).hex(),
                    following=raw(n+2).hex())


class TurnX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(k)) for k in range(107,123)]
        self.assertEqual(len(x.STEPS),87)
        self.assertEqual([k for q in shapes for k in q['joins']],[3201,3475,3505])
        self.assertEqual([k for q in shapes for k in q['base']],
                         [3202,3247,3278,3374,3452,3476,3506,3526,3559,3590,3635])
        self.assertEqual(shapes[0]['period'],[2086,2086,2086,2090,2098,2107,2115])
        self.assertEqual(shapes[4]['period'],[2462,2475,2489,2503,2517])
        self.assertEqual(shapes[12]['period'],[2656,2673,2690,2708,2726,2744])
        self.assertEqual(x.name(3201,0),'turn')
        self.assertEqual(x.name(3202,1),'fallBaseOld')
        self.assertEqual(x.name(3559,2),'fallBaseNew')
        self.assertEqual(x.name(3560,255),'brake')
        self.assertEqual(x.name(3346,0),'cancel')
        for k in (3200,3208,3347,3639):
            self.assertRaises(ValueError,x.period,k)
        self.assertRaises(ValueError,x.name,3202,256)

    def test_credit(self):
        self.assertEqual(x.credit(3229),(16,-1,230,False))
        self.assertEqual(x.credit(3232),(16,0,230,False))
        self.assertEqual(x.credit(3338),(15,-1,243,True))
        self.assertEqual(x.credit(3346),(15,0,243,False))
        self.assertEqual(x.credit(3350),(14,-1,243,False))
        self.assertEqual(x.credit(3354),(14,0,243,False))
        self.assertEqual(x.credit(3566),(13,-1,266,False))
        self.assertEqual(x.credit(3567),(13,0,266,False))
        self.assertEqual(sample(111)['pending'],65535)
        self.assertRaises(ValueError,x.bind,sample(111)|dict(pending=0))
        self.assertRaises(ValueError,x.bind,sample(119)|dict(braking=0))
        for packet in (114,121):
            self.assertEqual(sample(packet)['mask'],519)
            self.assertRaises(ValueError,x.bind,sample(packet)|dict(mask=517))
        self.assertRaises(ValueError,x.bind,sample(118)|dict(step=3526))

    def test_ceiling(self):
        self.assertEqual(x.initial(107,3200,28),x.more.initial(107,3200,28))
        self.assertEqual(x.energy(3203)-x.energy(3204),6108)
        self.assertEqual(x.energy(3204)-x.energy(3205),457140)
        self.assertEqual(x.cadence(74,0,3203)['horizon'],0xffffffff)
        self.assertEqual(x.cadence(74,0,3203)['braking'],0)
        self.assertEqual(x.cadence(78,0,3333)['braking'],1)
        self.assertEqual(x.cadence(78,0,3332)['braking'],0)
        self.assertEqual(x.slot(74)-x.slot(75),39*65)
        self.assertRaises(ValueError,x.initial,107,3200,2)
        self.assertRaises(ValueError,x.plan,74,1)
        self.assertRaises(ValueError,x.cadence,73,0,3201)
        stale=raw(74)
        struct.pack_into('<I',stale,40,7673**2)
        self.assertRaises(ValueError,x.bind,sample(107)|dict(successor=stale.hex()))
        self.assertRaises(ValueError,x.bind,sample(107)|dict(following=raw(74).hex()))
