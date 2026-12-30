"""X44 #2995. Queue and foreground observations around feature tick B29130."""
from hashlib import sha256
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhighcut as prior, wait_rxhighfg as fg, wait_rxhighgrid as grid
from joint import wait_rxmorex as motion

p = prior.p
BEGIN = prior.STOP
STOP = 9980349
FIRST = (9136425,9237352,9336521,9429205,9531212,9627509,9729821,9824370,9920572)


def observe(args,save=None):
    watch = p.r.j.cut.wake.state.x.win.watch
    stamps = {}
    class Capture(watch.Pause):
        def boundary(self,pc):
            t = self.cy-p.C
            if (t>BEGIN and not self.irq and self.flag(7) and not self.skip
                    and (pc==0x36304 or (0<t+p.C-self.rows[17][-1][-1]<=5
                         and any(-15000<first-t<=16000 for first in FIRST)))):
                n = (self.mem[0x168d]-5-48)%40+48
                stamps[t] = prior.sample(self,pc,n)
                if save is not None:
                    save(t,bytes(self.mem)+bytes(self.r))
            return super().boundary(pc)
    with patch.object(watch,'Pause',Capture),patch.object(prior,'STOP',STOP):
        history,earlier,old = prior.observe(args,save)
    return history,earlier,old,stamps


INPUTS = {
    'HIGHCUT':fg.PINS['HIGHCUT'],
    'MOREX':'e6a05dcce4a91d8b0779dc3f0aee20a1bdab5255d79d025df1c9b3c0d1dd30ca',
    'HIGHFG':'055af3dbc2866bb479776d949b9bfca7b42b2a4e1daba175c6a1ad1c831fc735',
    'HIGHGRID':'97abc16fb4f7a7891aa4c7fda76673688b1ee23abdc7eadc776d7808e7782b23',
}
FEATURE = 29130
FLAG = fg.date(FEATURE)
TAIL = 21*640+1919
SOURCES = (fg.AT,prior.CUTS[-2],motion.AT)
RING = range(63,76)
STEPS = (2879,2915,2949,2982,3017,3051,3087,3120,3154)


CUTS = (9133422, 9235867, 9333381, 9428074, 9526964, 9627236, 9729530, 9823576, 9919054)
PINS = {
    9133422:(0x3436a,8612,'8ff2cacacbb44bf826cbd72c545337e7f24b620b13480702377ebe1414b21e10'),
    9235867:(0x2793e,8609,'fb7017a20d5a0d4d021efb786758455025570d11a845287eee653b0b275ff0d5'),
    9333381:(0x34220,8612,'5b85a670eb27b4e1ee68eb73d2eefc01d99eb6229bed5b7afcdc170aca70331a'),
    9428074:(0x3babc,8589,'edbfcbcb5782539b75d6dcbd4f69eb8e79f0e6a6bb1a314278da3c4f4205c589'),
    9526964:(0xd434,8623,'2e8bfba75203d2b3bf7f311e7ca00259335326e6932179a6dd8aba7e1930bbe2'),
    9627236:(0x1e694,8606,'7c1f2715c3fd3137caf349cfb88bf37ad9223fffaa8987c82e9c7d612b443041'),
    9729530:(0x1e25c,8609,'aefe40d44f2a8533f905c247078ba4dae175b0a7656dd38116c0a88969f402d2'),
    9823576:(0x66d8,8604,'5d9cb285be50b3d64e63586a99ee38eef6661836d689935a41996567d0177b39'),
    9919054:(0x6660,8604,'45c197015ca41b10424a012ce9a1692c97fab83a547d1b4d3c677dd62f81d812'),
}
# RX packet, completed X, next T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    9133422:(98,2879,9134801,9134810,9142938,86,0xb8,29),
    9235867:(99,2915,9237260,9237210,9241242,87,0x98,29),
    9333381:(100,2949,9334761,9335514,9339546,88,0xb8,29),
    9428074:(101,2982,9429527,9429722,9437850,89,0x98,29),
    9526964:(102,3017,9528340,9528026,9536154,89,0xb8,29),
    9627236:(103,3051,9628357,9630426,9634458,91,0x98,28),
    9729530:(104,3087,9730650,9732826,9732762,92,0x98,28),
    9823576:(105,3120,9824697,9827034,9831066,93,0x98,28),
    9919054:(106,3154,9920447,9921242,9929370,94,0x98,28),
}


def table(images):
    """Three full copies, including the wrap from slot 39 to slot 0."""
    rows = {}
    for at in SOURCES:
        image = images[at]
        if len(image)!=8736 or sha256(image).hexdigest()!=prior.PINS[at][-1]:
            raise ValueError('Different source memory or registers')
        for n in RING:
            raw = prior.descriptor(image,n)
            if rows.setdefault(n,raw)!=raw:
                raise ValueError('Changing queue entry',n)
    if sha256(b''.join(rows.values())).hexdigest()!=motion.TABLE:
        raise ValueError('Different ordered N63..75 table')
    xs = p.r.grid.z.job.moves()
    assert prior.slot(74)-prior.slot(75)==39*65
    for n,raw in rows.items():
        a = motion.plan(n)
        motion.validate_slot(raw,n,a['dx'])
        assert xs[n-14:n-12]==(a['first']-1373,a['last']-1372)
        if n<75:
            b = motion.plan(n+1)
            assert a['last']+1==b['first'] and a['gain']==prior.D*b['dx']
        if n<=64:
            assert a==prior.plan(n)
    assert motion.plan(74)['exitEnergy']==motion.plan(75)['vmax']**2<prior.RATE**2
    return rows


def window(row):
    """Each whole packet must be on one side of B29130."""
    at,packet = row['at'],row['packet']
    if type(packet) is not int or not 98<=packet<=106:
        raise ValueError('Unknown RX packet')
    first = FIRST[packet-98]
    stop = first+TAIL
    if row['firstByte']!=first or not at<first or fg.window(at,stop)!=0:
        raise ValueError('Different packet or foreground interval')
    fg.timer(row)
    if type(row['samples']) is not int or row['samples']!=int(packet>98):
        raise ValueError('Different pressure count across the feature tick')
    if packet==98:
        if stop>=FLAG or fg.pressure(row,fg.END)!=[FEATURE]:
            raise ValueError('B29130 could already be pending')
    elif at<=FLAG+grid.t.B_MAX or fg.pressure(row,fg.END):
        raise ValueError('Feature service not covered')
    b,o = grid.calendar(at,stop)
    if not b or row['nextB']!=b[0][1] or (o and row['nextO']!=o[0][1]):
        raise ValueError('Different scheduled flags')
    if not o and row['nextO']<=stop:
        raise ValueError('Unexpected overflow')
    return [packet,at,stop]


def verify(row,descriptors):
    at = row['at']
    if at not in PINS:
        raise ValueError('Unknown entry')
    pc,sp,pin = PINS[at]
    packet,step,t,b,o,commands,tx,size = CLOCKS[at]
    first = FIRST[packet-98]
    last,selected,ret = row['last17']
    if not (last<=selected<ret<at<=ret+5 and at<min(t,b,o,first)):
        raise ValueError('Expected opening after Timer1 before next flags and byte')
    for v,previous in ((22,b-4096),(23,o-16384)):
        event,start,mark = row['last'+str(v)]
        if not previous==event<=start<mark<at:
            raise ValueError('Different Timer0 history')
    p.inactive(row)
    off = row['compa'][-1][0]
    if (off-o)%64:
        raise ValueError('Different COMPA phase')
    x = step-1372
    reads = 68+22*(packet-15)
    motion_state = motion.initial(packet,step,size)
    n = motion_state['n']
    if n+2>74:
        raise ValueError('Expected successors within the checked slots')
    active = bytearray(descriptors[n])
    active[60:64] = motion_state['remaining'].to_bytes(4,'little')
    result = dict(packet=packet,step=step,firstByte=first,repeat=0,**row)
    expected = dict(pc=pc,sp=sp,memory=pin,commands=commands,txenabled=tx,received=reads,
        reads=reads,fifo=0,irq=0,enabled=1,skip=False,sticky=False,last=last,nextT=t,
        nextB=b,nextO=o,top=t-last-1,ticks=0,samples=int(packet>98),high=128,unused=0,
        tool=0x2a1,temperature=[190.,210.],bed=dict(channel=1,target=0,request=0),
        neutral=True,xyz=[x,0,256],xy=[x,0,x,0],z=[256,256,0,0,0],
        descriptorNow=active.hex(),successor=descriptors[n+1].hex(),following=descriptors[n+2].hex(),
        nextA=None,ocrA=((off-o)//64-1)%256,counter0=((at-o)//64)%256,flags=2*int(at>=off+16384),
        **motion_state)
    for key,value in expected.items():
        if result[key]!=value:
            raise ValueError(f'X{step} field {key}',result[key],value)
    window(result)
    return result


def queue(events,windows):
    depth = 29
    low = depth
    counts = [0,0]
    if [n for n,_,_ in windows]!=list(range(98,107)):
        raise ValueError('Missing packet window')
    last = motion.AT
    for date,old,new,pc in events:
        if not last<date<=windows[-1][-1]:
            raise ValueError('Disordered or out-of-range queue change')
        last = date
        if old!=depth or (new-old,pc) not in ((-1,0x28484),(1,0x1707a)):
            raise ValueError('Different queue writer or depth')
        depth = new
        low = min(low,new)
        counts[new>old] += 1
    minima = []
    for packet,at,stop in windows:
        start = ([29]+[new for date,_,new,_ in events if date<at])[-1]
        if start!=(29 if packet<=102 else 28):
            raise ValueError('Unexpected packet occupancy')
        minima.append(min([start]+[new for date,_,new,_ in events if at<=date<=stop]))
    if (low,depth,counts,minima)!=(27,28,[10,9],[29,29,29,28,28,28,28,28,28]):
        raise ValueError('Different queue evolution')
    return dict(minimum=low,last=depth,removed=counts[0],published=counts[1],windows=minima)


def observed(directory,windows):
    actual = p.r.j.v.host.actual
    checks = []
    for ms,(pin,_) in actual.PINS.items():
        data = actual.load(directory/f'pause-{ms}.json',pin)
        times = [t-p.C for t in data['rows']['22'][FEATURE-1]]
        assert times==[FLAG,9184083,9184166,9184413]
        assert windows[0][-1]<FLAG<times[-1]<=FLAG+grid.t.B_MAX<windows[1][1]
        assert times[-1]-times[1]==330<=336
        events = [(t-p.C,a,b,pc) for t,a,b,pc in data['depths']
                  if motion.AT<t-p.C<=windows[-1][-1]]
        checks.append((events,queue(events,windows),times))
    assert len(checks)==4 and checks==[checks[0]]*4
    _,depths,service = checks[0]
    return depths,service


def finish(history,earlier,old,stamps,images,postfg,highfg,highgrid,morex,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    result = prior.finish(history,earlier,old,images[prior.BASE],images[prior.START],postfg)
    if sha256(('WAIT_RXHIGHCUT '+p.line(result)+'\n').encode()).hexdigest()!=INPUTS['HIGHCUT']:
        raise ValueError('Different HIGHCUT history')
    base = p.fg.s.load('HIGHFG',highfg.read_bytes(),INPUTS['HIGHFG'])
    clock = p.fg.s.load('HIGHGRID',highgrid.read_bytes(),INPUTS['HIGHGRID'])
    paths = p.fg.s.load('MOREX',morex.read_bytes(),INPUTS['MOREX'])
    assert paths['table']==motion.TABLE and paths['at']==motion.AT
    assert base['prior']['HIGHCUT']==INPUTS['HIGHCUT']
    assert base['posts'][-1]==[FEATURE,FLAG] and clock['ticks'][-1]==[FEATURE,FLAG,336]
    assert base['through']==clock['through']==fg.END==grid.END
    assert base['guards']['through']==clock['guard']['through']==fg.END+grid.t.B_MAX
    assert base['eInhibit']==0 and base['arbitraryExtra']==6 and base['narrow'][0]==170
    assert clock['first']==list(grid.TIMES) and tuple(clock['first'][7:])==FIRST
    assert result['extra'][-1]['at']==motion.AT and result['extra'][-1]['queue'][-1]==29
    assert set(CLOCKS)==set(PINS)==set(CUTS)<=stamps.keys()
    raw = table(images)
    rows = [verify(stamps[at],raw) for at in CUTS]
    assert [r['packet'] for r in rows]==list(range(98,107))
    assert tuple(r['step'] for r in rows)==STEPS
    assert [r['n'] for r in rows]==[63,64,65,66,67,69,70,71,72]
    assert paths['motion']==[motion.bind(r) for r in rows]
    windows = [window(r) for r in rows]
    assert all(a[-1]<b[1] for a,b in zip(windows,windows[1:]))
    assert base['packets'][-1][-1]<windows[0][1] and windows[-1][-1]<STOP
    depths,service = observed(directory,windows)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=INPUTS,table=motion.TABLE,sources=SOURCES,lines=[dict(n=n,**motion.plan(n)) for n in raw],
                cuts=rows,windows=windows,feature=service,depths=depths)


def run(postfg,highfg,highgrid,morex,directory,*args):
    images = {}
    def capture(at,raw):
        if at in (*SOURCES,prior.BASE,prior.START):
            images[at] = raw
    values = observe(args,capture)
    return finish(*values,images,postfg,highfg,highgrid,morex,directory)


if __name__=='__main__':
    print('WAIT_RXMORECUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
