from types import SimpleNamespace
from unittest import TestCase

from joint import wait_rxshiftpost as p


def inputs(front=p.FRONT):
    first = p.grid.TIMES[0]
    row = dict(packet=123,firstByte=first,nextT=first+1104,step=3657,nextA=None)
    shape = dict(first=3658,stop=3663,base=[3659])
    model = SimpleNamespace(bind=lambda row:shape,period=lambda k:2772,name=lambda k,d:'plain')
    paths = dict(plain=dict(old=[240,242,244,349,406,408],fresh=[170,171,172,349,406,408],
                            ret=[215,217,218,219,220,221],afterAnchor=756,anchor=[572,626],
                            minimum=235,afterProbe=115))
    wide = p.rx.costs(paths,front,True)
    service = p.tail.tail.n.response(wide,345,85,p.rx.GAP)
    clock = dict(booking=3659,flags=[first+i for i in (1104,4444,7896,11236,14576,17916)],
                 pulse=first+4971,off=first+7441,wide=wide,service=service,
                 inside=[240,242,244,349,406,408])
    return row,p.grid.calendar(first-906,first+15359),paths,front,clock,model


class ShiftPost(TestCase):
    def test_deadlines(self):
        for front,by,margin in ((p.FRONT,[1258,1645,1784],170),(p.BED,[1258,1621,1760],194)):
            row = p.reads(*inputs(front))
            self.assertEqual(row['byRun'],by)
            self.assertEqual(row['critical'],[12,13,14,15,18,19,20,21])
            self.assertEqual([min(r[0] for r in band['margins']) for band in row['capacity']],
                             [margin,margin+6])

    def test_anchor(self):
        args = 2772,5016,756,396,172,558
        proof = p.capacity(*args)
        self.assertEqual(proof[0]['margins'][0],[459,3169,5075,270])
        self.assertEqual(proof[0]['margins'][-1],[170,2768,5966,0])
        self.assertEqual(p.capacity(2772,5016,925,*args[3:])[0]['margins'][-1][0],1)
        self.assertRaises(ValueError,p.capacity,2772,5016,926,*args[3:])
        self.assertRaises(ValueError,p.capacity,2771,*args[1:])
        self.assertRaises(ValueError,p.capacity,*args[:-1],1600)

    def test_change(self):
        for i,k,v in ((0,'nextA',12000000),(0,'step',3658),(4,'booking',3660),(4,'off',0)):
            args = inputs()
            args[i][k] = v
            self.assertRaises(ValueError,p.reads,*args)
        args = inputs()
        args[1][1].pop()
        self.assertRaises(ValueError,p.reads,*args)
        args = inputs()
        args[2]['plain']['anchor'][0] = 171
        self.assertRaises(ValueError,p.reads,*args)
        args = inputs()
        args[4]['service']['compb'] -= 1
        self.assertRaises(ValueError,p.reads,*args)
