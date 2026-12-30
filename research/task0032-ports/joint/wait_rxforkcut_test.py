from unittest import TestCase

from joint import wait_rxforkcut as p


class ForkCut(TestCase):
    def setUp(self):
        self.row=dict(firstByte=31147637,at=31146026,last=31145402,
                      last17=[31145402,31145402,31146025],nextT=31148403,top=3000,
                      irq=0,enabled=1,skip=False,queue=[0,1,1,0],lead=0,pending=0,nextA=None,mask=517)
        self.raw=bytearray(8736)
        self.raw[0x6f]=2
        self.raw[0x81]=9
        self.raw[0x88:0x8a]=(3000).to_bytes(2,'little')

    def test_retirement(self):
        self.assertEqual(p.retire(self.row,self.raw),31148403)
        for change in (dict(last=31145401),dict(at=31146025),dict(nextT=31148404),dict(irq=1)):
            self.assertRaises(ValueError,p.retire,self.row|change,self.raw)
        self.raw[0x81]=1
        self.assertRaises(ValueError,p.retire,self.row,self.raw)

    def test_gap(self):
        self.assertEqual(p.warmup(self.row,31247476)['margin'],928)
        self.assertRaises(ValueError,p.warmup,self.row|dict(pending=1),31247476)
        self.assertRaises(ValueError,p.warmup,self.row|dict(queue=[0,1,2,1]),31247476)
        self.assertRaises(ValueError,p.warmup,self.row,31247475)

    def test_earlier_o(self):
        row=dict(last23=[23134874,23134875,23134955],at=23146907)
        self.assertEqual(p.previous(row,23,16384,23151258),23134955)
        self.assertRaises(ValueError,p.previous,row|dict(at=23134955),23,16384,23151258)
        self.assertRaises(ValueError,p.previous,row,23,16384,23151259)

    def test_plateau(self):
        self.raw[0x487]=1
        self.raw[0x200]=9
        self.raw[0x4fd]=1
        row=self.row|dict(nextB=31146714,xy=[6796,0,6796,0],z=[251,256,0,-5,-5])
        motion=dict(x=8168,lastX=8168,z=251,through=31247476)
        result=p.plateau(500,row,self.raw,motion)
        self.assertEqual(result['at'],31179482)
        self.assertTrue(result['inWindow'])
        self.assertRaises(ValueError,p.plateau,500,row,self.raw,motion|dict(lastX=8229))
        self.raw[0x4fc]=1
        self.assertRaises(ValueError,p.plateau,500,row,self.raw,motion)
