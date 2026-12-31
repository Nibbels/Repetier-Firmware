from hashlib import sha256
from struct import pack_into
from unittest import TestCase

from joint import wait_rxforkm400 as m


def example():
    row=dict(packet=271,n=234,queue=[m.later.more.m.slot(234),39,2,3],at=1000,
             commands=263,reads=5700,received=5700,firstByte=1500,through=9179,
             nextT=1200,step=8120,curve='narrow',posts=[],ticks=0,irq=0)
    path=dict(at=1000,firstByte=1500,through=9179,nextT=1200,first=8121,stop=8123,
              steps=[dict(x=8121),dict(x=8122)],times={'8121':dict(flag=1200,low=4000),
              '8122':dict(flag=5200,low=3980)},excluded=9180)
    data=bytearray(8736)
    pack_into('<HBBB',data,0x168b,*row['queue'])
    start=m.later.more.m.slot(235)
    pack_into('<BBBBIIII',data,start,207,0,0,159,30,0,0,3)
    pack_into('<IIIHHHHIB',data,start+40,4000**2,0,0,4000,3000,3500,152,30,0)
    row['memory']=sha256(data).hexdigest()
    return row,path,data


class Waiting(TestCase):
    def test_charge_every_step(self):
        r,p,_=example()
        self.assertEqual(m.cover(271,r,p),dict(count=3,charged=2,remaining=1,margin=1))
        self.assertRaises(ValueError,m.cover,271,r|dict(queue=[r['queue'][0],39,1,2]),p)

    def test_earlier_timer(self):
        r,p,_=example()
        p['times']['8122']['low']-=1
        self.assertRaises(ValueError,m.cover,271,r,p|dict(excluded=9179))
        self.assertRaises(ValueError,m.cover,271,r,p)
        self.assertRaises(ValueError,m.cover,271,r,p|dict(steps=p['steps'][:1]))

    def test_active_command_and_posts(self):
        r,p,_=example()
        for change in (dict(commands=264),dict(posts=[34017]),dict(ticks=1),dict(irq=1),
                       dict(curve='bedOff'),dict(step=8121),dict(received=5701)):
            self.assertRaises(ValueError,m.cover,271,r|change,p)

    def test_whole_gap_equality_and_wrap(self):
        r,_,data=example()
        limit=r['at']+29*1072
        self.assertEqual(m.resident(r,data,limit-1)['remaining'],2)
        self.assertRaises(ValueError,m.resident,r,data,limit)
        self.assertRaises(ValueError,m.resident,r,data[:-1],limit-1)

    def test_no_early_drain_or_fault(self):
        r,_,data=example()
        for a,b in ((0x4b8,1),(0xaa2,1),(0xa9d,7),(0xa6a,1),(0xa43,1),(0x168f,4)):
            raw=data.copy()
            raw[a]=b
            row=r|dict(memory=sha256(raw).hexdigest())
            self.assertRaises(ValueError,m.resident,row,raw,12000)

    def test_incomplete_slot_or_changed_axis(self):
        r,_,data=example()
        for i in (0,1,4,8,12,16,60,64):
            raw=data.copy()
            raw[m.later.more.m.slot(235)+i]^=8
            self.assertRaises(ValueError,m.resident,r|dict(memory=sha256(raw).hexdigest()),raw,12000)
