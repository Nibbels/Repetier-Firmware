from unittest import TestCase
from joint import wait_rxforkclear as c


class Clear(TestCase):
    front=[176,177,179,181,183,185,209]

    def test_idle(self):
        row=dict(at=20,enabled=True,irq=0,skip=False,fifo=0,reads=5000,received=5000,
                 sticky=False,nextT=80,mask=517,flags=2,active0=[],nextA=None,
                 nextB=40,nextO=50,pending=0,firstByte=21,curve='narrow')
        self.assertEqual(c.idle(row),80)
        for changes in (dict(sticky=True),dict(fifo=1),dict(at=21),dict(reads=4999),
                        dict(received=5001),dict(nextT=20),dict(irq=1),dict(skip=True),
                        dict(mask=519),dict(nextA=45),dict(pending=1),dict(curve='bedOff'),
                        dict(flags=4),dict(active0=[['B',18]])):
            self.assertRaises(ValueError,c.idle,row|changes)

    def test_prices(self):
        cal=([(33728,6,495)],[(9061,5,80)])
        self.assertEqual(c.service(cal,self.front),dict(compb=755,overflow=836))
        self.assertRaises(ValueError,c.service,([(1,6,499)],cal[1]),self.front)
        self.assertRaises(ValueError,c.service,(cal[0],[(1,5,86)]),self.front)
        self.assertRaises(ValueError,c.service,cal,[170,*self.front[1:]])

    def test_final_byte(self):
        last=20000+21*640
        selection=last+84+176
        def read(next_t):
            return c.reads(20000,([],[]),self.front,dict(compb=599,overflow=680),next_t)
        result=read(selection+83)
        self.assertEqual(result['byRun'],[293,376,460])
        self.assertEqual(result['returnMargin'],1)
        self.assertEqual(result['latestSelection'],selection)
        self.assertRaises(ValueError,read,selection+82)
        self.assertRaises(ValueError,read,selection)

    def test_preceding_heavy(self):
        cal=([(33728,10,495),(33729,4106,270)],[(9061,-54,80)])
        clock=c.service(cal,self.front)
        result=c.reads(4000,cal,self.front,clock,30000)
        self.assertEqual(result['peakPair'],270)
        self.assertEqual(result['byRun'][0],564)
