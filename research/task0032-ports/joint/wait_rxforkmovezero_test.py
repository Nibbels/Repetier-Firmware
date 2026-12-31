from unittest import TestCase

from joint import wait_rxforkmovezero as z


class ForkMoveZero(TestCase):
    def test_waiting_cut(self):
        r=dict(at=20,reads=10,received=10,irq=0,nextT=21,sticky=False,fifo=0,flags=5,mask=517)
        self.assertEqual(z.front({20:r,21:r|dict(irq=1)},11,22,10),r)
        for bad in (dict(received=11),dict(fifo=1),dict(sticky=True),dict(flags=2,mask=519),
                    dict(nextT=20)):
            self.assertRaises(ValueError,z.front,{20:r|bad},11,22,10)

    def test_paths(self):
        short,long=dict(advance=152),dict(advance=147)
        self.assertEqual(z.kinds(short,False,True,True,False),['repeat'])
        self.assertEqual(z.kinds(long,False,True,False,True),['wrapJoin'])
        self.assertEqual(z.kinds(short,True,False,False,False),['baseNew','baseOld'])
        self.assertEqual(z.kinds(long,True,False,False,False),['keepNew','keepOld'])
        self.assertEqual(z.kinds(long,False,True,False,False),['roundJoin'])
        self.assertRaises(AssertionError,z.kinds,short,True,True,False,False)

    def test_pending_b(self):
        raw=bytearray(8736)
        raw[512],raw[0x487]=1,1
        b=z.height.date(32812)
        row=dict(nextB=b,last22=[b-4096],flags=4,mask=517,at=b+35)
        self.assertEqual(z.phase(row,raw,32812),(1,0,0))
        self.assertRaises(ValueError,z.phase,row|dict(flags=0),raw,32812)
        self.assertRaises(ValueError,z.phase,row|dict(at=b+4096),raw,32812)

    def test_correction_deadline(self):
        b=z.height.date(32812)
        raw=bytearray(8736)
        raw[512],raw[0x487]=1,1
        event=dict(first=7086,owner=7124,level=-7,tick=32812,compare=b,flag=b+1000,ret=b+2500)
        row=dict(at=b-250,nextB=b,last22=[b-4096],flags=0,mask=517,xy=[5724,0,5724,0])
        r=dict(first=7097,stop=7102,through=b+999,level=-8,needsZTiming=True,levels=[-7]*6)
        self.assertEqual(z.attach(r,row,raw,[event])['margin'],1)
        self.assertRaises(AssertionError,z.attach,r|dict(through=b+1000),row,raw,[event])
        self.assertRaises(AssertionError,z.attach,r|dict(levels=[-8]*6),row,raw,[event])
