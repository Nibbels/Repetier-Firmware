from hashlib import sha256
import struct
from unittest import TestCase

from joint import wait_rxfullx as x
from joint.wait_rxtailx_test import sample


class FullX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(x,k)) for k in range(176,188)]
        self.assertEqual(len(x.STEPS),54)
        self.assertEqual(x.JOIN,())
        self.assertEqual(x.BASE,(4928,4961,4989,5022,5081,5114,5142,5203,5266))
        self.assertEqual(shapes[4]['period'],[3135]*4+[3139])
        self.assertEqual(shapes[9]['period'],[3172]*4)
        self.assertEqual(shapes[10]['period'],[2820]*4)
        self.assertRaises(ValueError,x.bind,sample(x,180)|dict(mask=517))
        self.assertRaises(ValueError,x.period,5242)

    def test_ramp(self):
        self.assertEqual(x.energy(5058)-x.energy(5059),151860)
        self.assertEqual(x.energy(5213)-x.energy(5212),457140)
        self.assertEqual(x.energy(5227),5675**2)
        self.assertEqual(x.credit(5226),(13,0,456,True))
        self.assertEqual(x.credit(5237),(13,0,457,False))
        self.assertEqual(x.name(5058,0),'brake')
        self.assertRaises(ValueError,x.bind,sample(x,186)|dict(lead=12))

    def test_z_branches(self):
        self.assertEqual(x.name(5201,2),'round')
        self.assertEqual(x.name(5201,2,True),'zRound')
        self.assertEqual(x.name(5203,1,True),'zKeepOld')
        self.assertEqual(x.name(5203,2,True),'zKeepNew')
        self.assertEqual(x.name(5203,2,'wait'),'waitKeepNew')
        self.assertEqual(x.name(5204,2,'wait'),'waitRound')
        self.assertEqual(len(list(x.section.trials(185))),9)
        self.assertRaises(ValueError,x.name,5266,2,True)
        self.assertRaises(ValueError,x.name,5201,0,'pulse')
        self.assertRaises(ValueError,x.bind,sample(x,185)|dict(z=[253,256,0,-4,-3]))

    def test_guard(self):
        data=bytearray(8736)
        struct.pack_into('<iiiii',data,0x45e,253,256,0,-3,-3)
        struct.pack_into('<i',data,0xa46,5200-1372)
        struct.pack_into('<H',data,0x482,1664)
        data[0x20d],data[0x487],data[0x673],data[0x109]=15,1,15,255
        struct.pack_into('<i',data,0x208,51017)
        pin=sha256(data).hexdigest()
        self.assertEqual(x.zguard(data,x.ENTRY,pin,x.section,185)['threshold'],51017)
        struct.pack_into('<i',data,0x208,51016)
        self.assertRaises(ValueError,x.zguard,data,x.ENTRY,pin,x.section,185)
        self.assertRaises(AssertionError,x.zguard,data,x.ENTRY,sha256(data).hexdigest(),x.section,185)
