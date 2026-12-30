import struct
from unittest import TestCase

from joint import wait_rxmorex as x


def raw(n,left=None):
    a=x.plan(n)
    data=bytearray(65)
    data[:4]=bytes((207,0,0,159))
    struct.pack_into('<IIII',data,4,a['dx'],0,0,a['de'])
    struct.pack_into('<IIIHHHHIB',data,40,58874929 if n<74 else 46526041,a['gain'],228570,
                     7673 if n<75 else 6821,a['start'],a['end'],a['advance'],
                     left if left is not None else a['dx'],0)
    return data


def sample(packet):
    row=x.initial(packet,x.WINDOWS[packet][0]-1,30)
    n=row['n']
    return row|dict(descriptorNow=raw(n,row['remaining']).hex(),successor=raw(n+1).hex(),
                    following=raw(n+2).hex())


class MoreX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(k)) for k in range(98,107)]
        self.assertEqual([q['base'] for q in shapes],
                         [[2886],[2917],[2950],[2988],[3019],[],[3090],[3125],[3156]])
        self.assertEqual([k for q in shapes for k in q['joins']],[2987,3018])
        self.assertEqual(x.name(3018,255),'join')
        self.assertEqual(x.name(3019,1),'baseOld')
        self.assertEqual(x.name(3019,2),'baseNew')
        self.assertEqual(x.name(3057,0),'plain')
        self.assertRaises(ValueError,x.name,3058,0)
        self.assertRaises(ValueError,x.name,3019,256)

    def test_cadence(self):
        self.assertEqual(x.cadence(63,0,2865),x.cut.cadence(63,0,2865))
        self.assertEqual(x.cadence(64,0,2915),x.cut.cadence(64,0,2915))
        self.assertRaises(ValueError,x.plan,63,1)
        self.assertRaises(ValueError,x.cadence,64,0,2865)
        for key in ('entryRate','phase','mask','lead','netE','reserve','remaining','step'):
            self.assertRaises(ValueError,x.bind,sample(102)|{key:0})

    def test_ceiling(self):
        self.assertEqual(x.locate(3200),(73,0))
        self.assertRaises(ValueError,x.classify,3201)
        self.assertRaises(ValueError,x.locate,3201)
        self.assertEqual(x.plan(74)['exitEnergy'],6821**2)
        self.assertEqual(x.plan(74)['vmax'],7673)
        self.assertEqual(x.plan(75)['vmax'],6821)
        stale=raw(74)
        struct.pack_into('<I',stale,40,7673**2)
        self.assertRaises(ValueError,x.bind,sample(106)|dict(following=stale.hex()))
