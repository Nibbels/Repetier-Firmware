import struct
from unittest import TestCase

from joint import wait_rxhighx as x


def raw(n,left=None):
    a=x.plan(n)
    data=bytearray(65)
    data[:4]=bytes((207,32 if n==56 else 0,0,159))
    struct.pack_into('<IIII',data,4,a['dx'],0,0,a['de'])
    nominal=3703+n%2
    struct.pack_into('<IIIHHHHIB',data,40,58874929,a['gain'],228570,7673,nominal,nominal,
                     a['advance'],left if left is not None else a['dx'],0)
    return data


def sample(packet):
    row=x.initial(packet)
    n=row['n']
    return row|dict(descriptorNow=raw(n,row['remaining']).hex(),successor=raw(n+1).hex(),
                    following=raw(n+2).hex())


class HighX(TestCase):
    def test_energy(self):
        for n in range(48,52):
            self.assertLess(x.z.plan(n)['exitEnergy'],x.plan(n)['exitEnergy'])
            self.assertEqual(x.z.plan(n)['ceiling'],x.plan(n)['exitEnergy'])
            stale=raw(n)
            struct.pack_into('<I',stale,40,x.z.plan(n)['exitEnergy'])
            self.assertRaises(ValueError,x.validate_slot,stale,n,x.plan(n)['dx'])

    def test_binding(self):
        shapes=[x.bind(sample(k)) for k in range(84,91)]
        self.assertEqual([a['base'] for a in shapes],[[2386],[2424],[2460],[2493],[],[2562],[2592]])
        self.assertEqual([a['joins'] for a in shapes[-2:]],[[2561],[2591]])
        for key in ('lead','step','phase','mask','reserve','entryRate','primary'):
            self.assertRaises(ValueError,x.bind,sample(89)|{key:0})

    def test_repeat(self):
        self.assertEqual(x.plan(55)['gain'],27428400)
        data=raw(55)
        struct.pack_into('<I',data,44,13714200)
        self.assertRaises(ValueError,x.bind,sample(90)|dict(successor=data.hex()))
        data=raw(56)
        data[1]=0
        self.assertRaises(ValueError,x.bind,sample(90)|dict(following=data.hex()))

    def test_paths(self):
        self.assertEqual(x.name(2591,2),'join')
        self.assertEqual(x.name(2592,255),'baseNew')
        self.assertEqual(x.name(2562,1),'baseOld')
        self.assertEqual(x.name(2529,0),'plain')
        self.assertEqual(x.period(2456),2086)
        self.assertRaises(ValueError,x.name,2598,0)
        self.assertRaises(ValueError,x.name,2386,256)
