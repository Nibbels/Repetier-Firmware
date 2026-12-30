from types import SimpleNamespace
from unittest import TestCase

from joint import wait_rxrisehot as p


def vector():
    return dict(old=[240,242,244,349,406,408],fresh=[170,171,172,349,406,408],
                ret=[215,217,218,219,220,221],afterAnchor=756,anchor=[572,626],
                minimum=235,afterProbe=115)


def warm(front=p.thermal.BED):
    first = p.grid.TIMES[0]
    row = dict(packet=188,firstByte=first,nextT=first+1867,step=5301,nextA=None)
    shape = dict(first=5302,stop=5307,base=[5304],joins=[5303])
    model = SimpleNamespace(bind=lambda row:shape,period=lambda k:2761,name=lambda k,d:'plain')
    paths = dict(plain=vector())
    wide = p.rx.costs(paths,front,True)
    service = p.tail.tail.n.response(wide,339,85,p.rx.GAP)
    clock = dict(booking=5304,flags=[first+i for i in (1867,5196,8525,11966,15295,18624)],
                 pulse=first+9052,off=first+11522,wide=wide,service=service,
                 inside=paths['plain']['old'])
    return row,p.grid.calendar(first-141,first+15359),paths,front,clock,model


def pending():
    first = p.grid.TIMES[9]
    row = dict(packet=197,step=5578,firstByte=first,reads=4072,received=4072,fifo=0,n=152,
               nextA=None,nextT=18969067,queue=[5576,37,36,39],successor='00',following='01')
    mid = dict(n=152,at=p.MID,memory=p.STAMP,pc=0x3438c,sp=8612,irq=0,enabled=1,skip=False,
               firstByte=first,reads=4074,received=4075,fifo=1,sticky=False,txenabled=0x98,
               flags=0,neutral=True,xyz=[4207,0,251],z=[251,256,0,-5,-5],ticks=0,
               last=18969067,top=4095,nextA=18972762,nextB=18973402,nextO=18973338,nextT=18973163,
               targets=[54605,54616],samples=1,compa=[[18943770,18943771,18943916],
               [18970138,18970162,18970393]],mask=519,ocrA=246,counter0=224,last17=[18971297],
               remaining=29,descriptorNow='02',successor='00',following='01')
    model = SimpleNamespace(initial=lambda n,k,q:dict(),validate_slot=lambda *args:None,
                            plan=lambda n:dict(dx=30),period=lambda k:2700,BASE={5579},
                            name=lambda k,d:'plain')
    return row,mid,model


class RiseHot(TestCase):
    def test_in_packet(self):
        for front,by,margin in ((p.thermal.BED,[1258,1615,1754],189),
                                (p.thermal.FRONT,[1258,1639,1778],165)):
            result = p.n188(*warm(front))
            self.assertEqual(result['byRun'],by)
            self.assertEqual(result['critical'],[18,19,20,21])
            self.assertEqual(result['margins'][-1],[margin,2757])

    def test_anchors(self):
        self.assertEqual(p.capacity(2761,9097,920,396,172)[-1],[1,2757])
        self.assertRaises(ValueError,p.capacity,2761,9097,921,396,172)
        self.assertRaises(ValueError,p.capacity,2761,8206,756,396,172)
        args = warm()
        args[1][1].pop()
        self.assertRaises(ValueError,p.n188,*args)
        args = warm()
        args[2]['plain']['anchor'][0] = 171
        self.assertRaises(ValueError,p.n188,*args)

    def test_cut(self):
        p.split(*pending())
        for key,val in (('fifo',0),('reads',4073),('nextA',18972698),('flags',2),('memory',''),
                        ('samples',2),('last17',[18971296]),('successor','01')):
            row,mid,model = pending()
            mid[key] = val
            self.assertRaises(ValueError,p.split,row,mid,model)

    def test_after_pulse(self):
        row,mid,model = pending()
        front = p.tail.FRONT
        paths = dict(plain=vector())
        wide = p.rx.costs(paths,front,True)
        service = p.tail.tail.n.response(wide,495,85,p.rx.GAP)
        args = (row['firstByte'],mid,paths,front,dict(wide=wide,service=service),model)
        result = p.right(*args,5584)
        self.assertEqual(result['byRun'],[1250,1710,1794])
        self.assertEqual(result['prices'],[433]*2+[1250]*17)
        self.assertEqual((result['done'],result['second']),(18973957,18976431))
        self.assertRaises(ValueError,p.right,*args,5583)
        model.BASE.add(5583)
        self.assertRaises(ValueError,p.right,*args,5584)
