from pathlib import Path
import sys
from unittest import TestCase

from joint import wait_rxpostcut as p


def first():
    at = 5177109
    pc,sp,pin = p.PINS[at]
    return dict(n=20,at=at,pc=pc,sp=sp,memory=pin,commands=54,received=1190,reads=1190,
                txenabled=0x98,queue=[4796,25,25,40],xyz=[167,0,256],xy=[167,0,167,0],
                z=[256,256,0,0,0],nextT=5180364,last=5175601,top=4762,nextB=5178074,
                nextO=5178010,last17=[5175601,5175602,5177108],last22=[5173978,5173979,5174062],
                last23=[5161626,5161626,5161706],sticky=False,
                compa=[[5142810,5142810,5143041],[5145370,5145600,5145745]],
                counter=390,ticks=0,samples=0,netE=27,lead=8,pending=0,mask=0x205,
                enabled=1,skip=False,irq=0,fifo=0,high=128,unused=0,tool=0x2a1,
                braking=0,drive='46240000000000000001000100',temperature=[190.,210.],
                bed=dict(channel=1,target=0,request=0),neutral=True,unchanged=True,nextSame=True,
                phase=2,remaining=16,delay=4069,completed=3933,rate=3933,energy=15468489,
                reserve=15468489,horizon=34)


class PostCut(TestCase):
    def test_direct_and_reloaded_curve(self):
        curve = [170,171,173,175,177,179,203]
        for c in (tuple(curve),curve):
            p.check_curve({'narrow':curve},{'curve':c})
        for c in (curve[:-1],curve[::-1],curve+[203]):
            self.assertRaises(ValueError,p.check_curve,{'narrow':curve},{'curve':c})

    def test_opening(self):
        row = p.verify(first())
        self.assertEqual((row['packet'],row['step'],row['firstByte']),(66,1539,5178333))
        self.assertEqual(row['firstByte']-p.fg.BEGIN,259)
        for k in ('n','at','pc','sp','memory','txenabled','queue','counter','ticks','samples',
                  'lead','pending','mask','sticky','fifo','nextB','nextO','nextT','top','phase',
                  'energy','rate','delay','remaining','unchanged','nextSame','neutral'):
            with self.subTest(field=k):
                self.assertRaises((ValueError,AssertionError),p.verify,first()|{k:None})

    def test_old_activities(self):
        row = first()
        for key in ('last17','last22','last23'):
            old = row[key].copy()
            old[0] -= 1
            self.assertRaises(AssertionError,p.verify,row|{key:old})
        row['last17'][-1] -= 5
        self.assertRaises(ValueError,p.verify,row)
        row = first()
        row['compa'][-1][-1] += 1
        self.assertRaises(ValueError,p.verify,row)

    def test_dispatcher(self):
        pc,sp,pin = p.PINS[p.DISPATCH]
        head = first()|dict(at=p.DISPATCH,pc=pc,sp=sp,memory=pin,n=21,counter=34,
            received=1212,reads=1212,xyz=[197,0,256],xy=[197,0,197,0],netE=32,lead=9,
            queue=[4861,26,26,40],last=5316414,top=4444,nextT=5320859,nextB=5321434,nextO=5325466,
            last17=[5316414,5316445,5318149],last22=[5317338,5317352,5317435],
            last23=[5309082,5309082,5309162],phase=18,energy=17783089,reserve=17783089,
            horizon=39,rate=4217,completed=4217,delay=3795,
            compa=[[5303514,5303514,5303745],[5306074,5306074,5306219]])
        self.assertEqual(p.verify(head)['step'],1569)
        for key,value in dict(ticks=1,samples=1,bed=head['bed']|dict(request=1),pc=0x36306,
                              sp=sp-3,tool=0,temperature=[190.,0.]).items():
            self.assertRaises((AssertionError,ValueError),p.verify,head|{key:value})


def replay(data,row):
    """Compare service starts and real returns, including B's fourth timestamp."""
    at = p.C+row['at']
    reads,commands,net = row['reads'],row['commands'],row['netE']
    assert data['reads'][reads-1][1]<at<data['received'][reads][0]==p.C+row['firstByte']
    assert data['commands'][commands-1]<at<data['commands'][commands]
    assert data['extruder'][2*net-1][0]<at<data['extruder'][2*net][0]
    for v,key in [('17','nextT'),('22','nextB'),('23','nextO')]:
        events = data['rows'][v]
        i = next(i for i,e in enumerate(events) if e[1]>=at)
        assert events[i][0]-p.C==row[key] and i and events[i-1][-1]<at
        assert [t-p.C for t in events[i-1][:3]]==row['last'+v]
    pulses = data['rows']['21']
    i = next(i for i,e in enumerate(pulses) if e[1]>=at)
    assert [[t-p.C for t in e] for e in pulses[i-2:i]]==row['compa']
    if row['mask']&2:
        assert pulses[i][0]-p.C==row['nextA']


def traces(directory,rows):
    actual = p.r.j.v.host.actual
    for ms,(pin,_) in actual.PINS.items():
        data = actual.load(directory/f'pause-{ms}.json',pin)
        for row in rows:
            replay(data,row)


if __name__=='__main__':
    report = p.fg.s.load('POSTCUT',Path(sys.argv[2]).read_bytes(),
        '291728838e009ec5a03b8ec12c9b90818f4a1078f25f3b0f8c96e56969747915')
    traces(Path(sys.argv[1]),[report['dispatcher'],*report['cuts']])
