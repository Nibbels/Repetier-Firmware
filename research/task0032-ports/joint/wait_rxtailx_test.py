import struct
from unittest import TestCase

from joint import wait_rxtailx as x


def sample(model,packet):
    mem=bytearray(8704)
    for n in model.RING:
        a=model.plan(n)
        b=model.slot(n)
        mem[b:b+4]=bytes((207,0,0,159))
        struct.pack_into('<IIII',mem,b+4,a['dx'],0,0,a['de'])
        struct.pack_into('<IIIHHHHIB',mem,b+40,a['exitEnergy'],a['gain'],228570,
                         a['vmax'],a['start'],a['end'],a['advance'],a['dx'],0)
    return model.synthetic(mem,packet,30)


class TailX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(x,k)) for k in range(139,159)]
        self.assertEqual(len(x.STEPS),95)
        self.assertEqual(x.JOIN,(4145,4237,4389,4450))
        self.assertEqual(x.BASE,(4123,4146,4199,4238,4260,4278,4352,4370,4390,4428,4489))
        self.assertEqual([set(q['period']) for q in shapes],[{2953}]*5+[{3092}]*11+[{3080}]*4)
        self.assertEqual(x.name(4195,255),'cap')
        self.assertEqual(x.name(4199,1),'capOld')
        self.assertEqual(x.name(4199,2),'capNew')
        self.assertEqual(x.name(4450,0),'wrapJoin')
        self.assertRaises(ValueError,x.name,4123,256)
        for k in (4094,4122,4200,4420,4441,4490):
            self.assertRaises(ValueError,x.period,k)

    def test_bridge(self):
        self.assertEqual(x.initial(138,4073,30),x.prior.initial(138,4073,30))
        self.assertEqual(x.energy(4200)-x.energy(4201),310075)
        self.assertEqual(x.energy(4201)-x.energy(4202),457140)
        self.assertEqual(x.credit(4205),(13,0,339,False))
        self.assertEqual(x.credit(4206),(12,-1,339,False))
        self.assertEqual(x.credit(4207),(12,0,339,False))
        self.assertEqual(x.credit(4489),(12,0,371,True))
        self.assertEqual(x.energy(4421)-x.energy(4420),217791)
        self.assertEqual(x.section.delay(4420),3086)
        self.assertEqual(x.slot(114)-x.slot(115),39*65)
        self.assertRaises(ValueError,x.plan,115,1)
        self.assertRaises(ValueError,x.bind,sample(x,144)|dict(lead=13))

    def test_off_and_z(self):
        self.assertEqual(sample(x,140)['step'],4122)
        for packet in (144,154):
            self.assertEqual(sample(x,packet)['mask'],519)
            self.assertRaises(ValueError,x.bind,sample(x,packet)|dict(mask=517))
        self.assertEqual(sample(x,155)['z'],[255,256,0,-1,-1])
        self.assertEqual(sample(x,156)['z'],[254,256,0,-2,-2])
        self.assertRaises(ValueError,x.bind,sample(x,156)|dict(z=[255,256,0,-1,-1]))
        self.assertRaises(ValueError,x.bind,sample(x,156)|dict(z=[254,256,0,-2,-1]))
        self.assertRaises(ValueError,x.bind,sample(x,156)|dict(xyz=[3073,0,255]))
