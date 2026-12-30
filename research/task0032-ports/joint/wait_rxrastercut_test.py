from unittest import TestCase

from joint import wait_rxrastercut as r


def first():
    at,pc,sp,pin = r.PINS[17]
    return dict(n=17,at=at,pc=pc,sp=sp,memory=pin,commands=49,received=1102,reads=1102,
                queue=[0x11f9,22,21,39],xyz=[62,0,256],xy=[62,0,62,0],z=[256,256,0,0,0],
                nextT=4636666,last=4630832,top=5833,nextB=4637402,nextO=4637338,
                compa=[[4631578,4631732,4631963],[4634330,4634330,4634475]],
                counter=258,ticks=0,samples=0,netE=15,lead=7,pending=0,mask=0x205,
                enabled=1,skip=False,irq=0,fifo=0,high=128,unused=0,tool=0x2a1,
                braking=0,drive='46240000000000000001000100',temperature=[190.,210.],
                neutral=True,unchanged=True,nextSame=True,**r.cadence(17))


class RasterCut(TestCase):
    def test_cadence(self):
        for n,k,energy,completed,rate,period in [(17,1434,10137649,3111,3183,5085),
                (18,1464,12271009,3468,3503,4591),(19,1495,13185289,3567,3631,4446)]:
            p = r.cadence(n)
            self.assertEqual((p['energy'],p['completed'],p['rate'],p['delay']),
                             (energy,completed,rate,period))
            self.assertEqual(r.grid.plan(n)['first'],k)
            self.assertLess((period-1)*(completed+rate),32000000)
            self.assertGreaterEqual(period*(completed+rate),32000000)
        for n in (16,20,17.,False):
            self.assertRaises(ValueError,r.cadence,n)

    def test_opening(self):
        a = first()
        self.assertEqual(r.verify(a)['step'],1434)
        for k in ('at','pc','sp','last','nextT','top','nextB','nextO','commands','reads',
                  'enabled','lead','pending','phase','mask','energy','completed','rate',
                  'delay','samples','queue','counter','unchanged','nextSame','neutral'):
            with self.subTest(field=k):
                self.assertRaises((ValueError,AssertionError),r.verify,a|{k:None})
        a['compa'][-1][-1] += 1
        self.assertRaises(AssertionError,r.verify,a)

    def test_before_next_flag(self):
        for n,(at,pc,sp,pin) in r.PINS.items():
            k,end,last,t,b,o,*_ = r.SPEC[n]
            self.assertLess(end,at)
            self.assertLess(at,min(t,b,o))
            self.assertGreater(t-end,2000)


def traces(directory):
    """Check observable times against every pinned replay, independent of the live RAM."""
    for ms,(pin,_) in r.j.v.host.actual.PINS.items():
        data = r.j.v.host.actual.load(directory/f'pause-{ms}.json',pin)
        for n,(at,pc,sp,digest) in r.PINS.items():
            k,end,last,t,b,o,reads,commands,net,lead,phase = r.SPEC[n]
            absolute = r.C+at
            assert data['reads'][reads-1][1]<absolute<data['received'][reads][0]
            assert data['received'][reads][0]-r.C=={17:4706306,18:4864305,19:5033308}[n]
            assert data['commands'][commands-1]<absolute<data['commands'][commands]
            assert data['extruder'][2*net-1][0]<absolute<data['extruder'][2*net][0]
            for vector,next_time in [('17',t),('22',b),('23',o)]:
                assert next(x[0] for x in data['rows'][vector] if x[0]>absolute)-r.C==next_time
            assert max(x[2] for x in data['rows']['21'] if x[2]<absolute)-r.C==end


if __name__=='__main__':
    from pathlib import Path
    import sys
    traces(Path(sys.argv[1]))
