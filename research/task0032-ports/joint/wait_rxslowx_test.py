import struct
from unittest import TestCase

from joint import wait_rxslowx as x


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
    row=x.initial(packet,x.WINDOWS[packet][0]-1,29)
    n=row['n']
    return row|x.position(packet,row['step'])|dict(descriptorNow=raw(n,row['remaining']).hex(),successor=raw(n+1).hex(),
                    following=raw(n+2).hex())


class SlowX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(k)) for k in range(123,139)]
        self.assertEqual(len(x.STEPS),78)
        self.assertEqual([k for q in shapes for k in q['joins']],
                         [3658,3688,3719,3841,3871,3902,3932,3962])
        self.assertEqual([k for q in shapes for k in q['base']],
                         [3659,3689,3742,3765,3818,3842,3872,3903,3933,3963,4004,4031,4075])
        self.assertEqual([set(q['period']) for q in shapes],
                         [{2772}]*5+[{2870}]*7+[{2953}]*4)
        self.assertEqual(x.name(3658,0),'join')
        self.assertEqual(x.name(3688,0),'roundJoin')
        self.assertEqual(x.name(3962,255),'capJoin')
        self.assertEqual(x.name(3765,1),'capOld')
        self.assertEqual(x.name(3963,2),'capNew')
        self.assertEqual(x.name(3964,255),'cap')
        for k in (3657,3663,3795,4078):
            self.assertRaises(ValueError,x.period,k)
        self.assertRaises(ValueError,x.name,3818,256)

    def test_credit(self):
        x.check_credit()
        self.assertEqual(x.initial(122,3633,28),x.prior.initial(122,3633,28))
        self.assertEqual([sample(k)['netE'] for k in range(123,139)],
                         [276,279,282,285,288,292,294,297,300,304,307,311,315,318,321,323])
        self.assertEqual(x.initial(129,3818,29)['mask'],519)
        self.assertEqual(sample(129)['mask'],517)
        self.assertEqual(x.credit(4077),(13,0,324,False))
        for packet in (128,129,134):
            row=sample(packet)
            self.assertRaises(ValueError,x.bind,row|dict(step=row['step']+1))
        self.assertRaises(ValueError,x.bind,sample(135)|dict(lead=12))

    def test_z_adjustment(self):
        self.assertEqual(sample(137)['z'],[256,256,0,0,0])
        self.assertEqual(sample(138)['xyz'],[2701,0,255])
        self.assertRaises(ValueError,x.bind,sample(138)|dict(z=[256,256,0,0,0]))
        self.assertRaises(ValueError,x.bind,sample(138)|dict(z=[255,256,0,-1,0]))
        self.assertRaises(ValueError,x.bind,sample(138)|dict(xyz=[2701,0,256]))

    def test_ceiling(self):
        self.assertEqual(x.plan(97)['dx'],x.plan(98)['dx'])
        self.assertEqual(x.plan(97)['gain'],30*457140)
        self.assertEqual(x.plan(99)['exitEnergy'],5420**2)
        self.assertEqual(x.cadence(99,0,3962)['horizon'],68)
        self.assertEqual(x.cadence(100,0,3993)['horizon'],65)
        self.assertRaises(ValueError,x.plan,97,1)
        self.assertRaises(ValueError,x.cadence,98,0,3962)
        stale=raw(99)
        struct.pack_into('<I',stale,40,5575**2)
        self.assertRaises(ValueError,x.bind,sample(134)|dict(successor=stale.hex()))
        self.assertRaises(ValueError,x.bind,sample(133)|dict(following=stale.hex()))
