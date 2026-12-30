"""X44 #2995. Active queue entries beyond the immutable N16 grid."""
from hashlib import sha256
import struct
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnextcut as prior

p = prior.p
STOP = 9036114
FIRST = (7725448,7820328,7925529,8017137,8118905,8216666,8314090,8438956,
         8547393,8639758,8743833,8836638,8943233,9035390)
PIN = '2d9da95787289c4416a18d3007bb1ed8f7a03dade47c3c487e4d040cbaeff7df'


def slot(n):
    if type(n) is not int or not 48<=n<88:
        raise ValueError('Expected a line in the N48 ring')
    return p.r.grid.slot(35)+65*((n+5)%40)


def descriptor(mem,n):
    b = slot(n)
    return bytes(mem[b:b+65])


def sample(cpu,pc,n):
    at = cpu.cy-p.C
    with patch.object(p.r,'slot',slot),patch.dict(prior.TIMES,{at:n}),patch.dict(prior.prior.TIMES,{at:n}):
        row = prior.sample(cpu,pc,n)
    for k in ('unchanged','nextSame','descriptor'):
        del row[k]
    row.update(descriptorNow=descriptor(cpu.mem,n).hex(),
               successor=descriptor(cpu.mem,n+1).hex(),
               following=descriptor(cpu.mem,n+2).hex(),
               entryRate=cpu.get(0x796,2),primary=cpu.get(0x798,4))
    return row


def observe(args,save=None):
    watch = p.r.j.cut.wake.state.x.win.watch
    stamps = {}
    class Capture(watch.Pause):
        def boundary(self,pc):
            t = self.cy-p.C
            if t==BASE and save is not None:
                save(t,bytes(self.mem)+bytes(self.r))
            if (t>=7706000 and not self.irq and self.flag(7) and not self.skip
                    and (pc==0x36304 or (0<t+p.C-self.rows[17][-1][-1]<=5
                         and any(0<first-t<=16000 for first in FIRST)))):
                n = (self.mem[0x168d]-5-48)%40+48
                if n<=65:
                    stamps[t] = sample(self,pc,n)
                    if save is not None:
                        save(t,bytes(self.mem)+bytes(self.r))
            return super().boundary(pc)
    with patch.object(watch,'Pause',Capture),patch.object(prior,'STOP',STOP):
        history,earlier = prior.observe(args)
    return history,earlier,stamps

BASE,START = 7590407,7706678
START_PIN = '13a1d96c5d2ddcda86ca6221dfedab5e018c31205132dc66b1dd7a3bffcbe97b'
TABLE = 'a556c048f479690df2a7969726c70bc4e4c7a77386e59667b7950cf7222774f1'
DE = (4,4,3,4,3,4,3,3,4,3,4,3,3,4,4,3,3)
D = p.r.grid.DROP
RATE = 7673
STEPS = (2385,2418,2455,2487,2523,2557,2590,2635,2673,2705,2742,2774,2811,2844)


def plan(n,repeat=0):
    """Geometry of a physical queue slot. N56 alone contributes two runs."""
    if (type(n) is not int or not 48<=n<=64 or type(repeat) is not int
            or not 0<=repeat<=int(n==56)):
        raise ValueError('Expected a published slot and a valid repetition')
    dx = 30+n%2
    first = 2379+sum(30+i%2 for i in range(48,n))+30*(int(n>56)+repeat)
    speed = 3703+n%2
    return dict(first=first,last=first+dx-1,dx=dx,de=DE[n-48],vmax=RATE,start=speed,
                end=speed,advance=152 if dx==30 else 147,exitEnergy=RATE**2,
                ceiling=RATE**2,gain=D*(61-dx)*(1+int(n==55)),repeats=1+int(n==56))


def table(old,head):
    """Check all seventeen complete descriptors in both dispatcher generations."""
    for mem,pin in ((old,prior.PINS[BASE][-1]),(head,START_PIN)):
        if len(mem)!=8736 or sha256(mem).hexdigest()!=pin:
            raise ValueError('Expected the checked SRAM and register images')
    result = {n:descriptor(head,n) for n in range(48,65)}
    if (any(raw!=descriptor(old,n) for n,raw in result.items())
            or sha256(b''.join(result.values())).hexdigest()!=TABLE):
        raise ValueError('Different grid beyond N47')
    assert plan(48)['first']==p.r.grid.plan(47)['last']+1
    xs = p.r.grid.z.job.moves()
    for n,raw in result.items():
        a = plan(n)
        assert raw[:4]==bytes((0xcf,32*int(n==56),0,0x9f))
        assert struct.unpack_from('<IIII',raw,4)==(a['dx'],0,0,a['de'])
        assert struct.unpack_from('<IIIHHHHIB',raw,40)==(a['exitEnergy'],a['gain'],D//2,
            RATE,a['start'],a['end'],a['advance'],a['dx'],0)
        for repetition in range(a['repeats']):
            run = plan(n,repetition)
            k = n+repetition+int(n>56)-15
            assert xs[k:k+2]==(run['first']-1373,run['last']-1372)
        if n<64:
            following = plan(n+1)
            assert a['gain']==D*following['dx']*following['repeats']
            assert a['first']+a['dx']*a['repeats']==following['first']
    return result


def cadence(n,repeat,step):
    a = plan(n,repeat)
    done = step-a['first']+1
    if type(step) is not int or not 0<=done<a['dx']:
        raise ValueError('Step outside the active line')
    base = sum(plan(k)['de']*plan(k)['repeats'] for k in range(48,n))+repeat*a['de']
    base += (a['de']*done+a['dx']-1)//a['dx']
    return dict(remaining=a['dx']-done,phase=(-done*a['de'])%a['dx'],entryRate=RATE,
                primary=a['dx'],rate=RATE,completed=RATE,delay=31999999//(2*RATE)+1,
                reserve=RATE**2,energy=RATE**2,horizon=(RATE**2-1)//D+1,braking=0,
                netE=132+base,lead=17)


HEADS = (7706678,8421651)
CUTS = (7724816,7819210,7924553,8015893,8118741,8215921,8310467,
        8437624,8546500,8638488,8742801,8836323,8940072,9034625)
PINS = {
    7706678:(0x36304,8687,'13a1d96c5d2ddcda86ca6221dfedab5e018c31205132dc66b1dd7a3bffcbe97b'),
    7724816:(0x665c,8604,'8416cc32d630baadfed0c430eaba1dc5322cc868e40e91341adf151c437052cf'),
    7819210:(0x3ba1a,8592,'506eb86a64460df629938757295103c57ae9216cf5175aa8908448a5122b7b13'),
    7924553:(0x3bba6,8592,'3b7c8e4cfee7477fa7a2d3e9bc16cf46596aaa0f0c96de17ef8b7934f4396b80'),
    8015893:(0x2788e,8608,'6f0812e55d0028f4d52d6c0825cd1aa8eb432bb313498c7112e2a7c85b32d2ed'),
    8118741:(0x3451a,8612,'aceb0ed8cc7f7afe0272466229c9b8071ce188c722dc3dc05d773b79ad81fd70'),
    8215921:(0x1e698,8606,'318e4d878ced953982a3b96ec54a2aa63daa94f8d80eb5ddb6fee7bb8336110e'),
    8310467:(0x1e69a,8684,'806794829db97a23722bb76b3f0c937007fc6f95b9989faa5e781a98f8b297e2'),
    8421651:(0x36304,8687,'fc1e12f6c1eb811fdb6cbce53975401856959d770ed0d47953f0149e88dac8f8'),
    8437624:(0x3ba4c,8589,'fc7883c498fbd74461825a72318e8a854981a842275c02fced6c8a1097338a5d'),
    8546500:(0x3bb1e,8589,'351c68b3f9c7d1e0747011cf3735dbfc83446f8dfe1913bb56ea333622bd9292'),
    8638488:(0x34408,8612,'100c81c3161b53d943c2b37e9181f7f6ae946d405a86f77c4f6bd6e283c51435'),
    8742801:(0x3bb20,8589,'fae9061728a03c364b98388eeb8a397ec2f89e99c6c0e878d374f8cfa1577773'),
    8836323:(0x34234,8612,'62dca9708b83a9effa64f531ec053a6177a4faaa23551a58afb1dce63f1d9b48'),
    8940072:(0x34200,8672,'f33dc6ed30f1593bb6904cb4494cb8b2b186662e0337b1a50146a5509309dbc9'),
    9034625:(0x278d2,8595,'03801cc41d84bb5d0109b92d8df6f70af6661b384533ba5205091772b5c9c270'),
}
# RX packet, completed step, T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    7706678:(84,2378,7706687,7709402,7717530,71,0x98,30),
    7724816:(84,2385,7726270,7725786,7733914,72,0x98,30),
    7819210:(85,2418,7820664,7819994,7832218,73,0x98,30),
    7924553:(86,2455,7926007,7926490,7930522,74,0x98,30),
    8015893:(87,2487,8017285,8016602,8028826,75,0x98,30),
    8118741:(88,2523,8120195,8119002,8127130,76,0x98,30),
    8215921:(89,2557,8217375,8217306,8225434,77,0x98,30),
    8310467:(90,2590,8311847,8311514,8323738,77,0xb8,30),
    8421651:(91,2629,8422505,8422106,8422042,78,0x98,29),
    8437624:(91,2635,8439017,8438490,8438426,79,0x98,29),
    8546500:(92,2673,8547832,8549082,8553114,80,0x98,30),
    8638488:(93,2705,8639881,8639194,8651418,81,0x98,30),
    8742801:(94,2742,8744134,8745690,8749722,82,0x98,30),
    8836323:(95,2774,8836392,8839898,8848026,83,0x98,29),
    8940072:(96,2811,8941451,8942298,8946330,84,0xb8,29),
    9034625:(97,2844,9036075,9036506,9044634,85,0x98,29),
}


def locate(step):
    hits = [(n,r) for n in range(48,65) for r in range(plan(n)['repeats'])
            if plan(n,r)['first']-1<=step<plan(n,r)['last']]
    if len(hits)!=1:
        raise ValueError('Missing or ambiguous active run')
    return hits[0]


def verify(row,descriptors):
    at = row['at']
    if at not in PINS:
        raise ValueError('Unknown observation')
    pc,sp,pin = PINS[at]
    packet,step,t,b,o,commands,tx,size = CLOCKS[at]
    n,repeat = locate(step)
    x = step-1372
    reads = 68+22*(packet-15)
    first = FIRST[packet-84]
    last = row['last']
    if at in HEADS:
        if pc!=0x36304 or sp!=p.r.j.META[2]:
            raise ValueError('Missing dispatcher')
    elif not row['last17'][-1]<at<=row['last17'][-1]+5:
        raise ValueError('Expected first foreground opening after Timer1')
    if not at<min(first,t,b,o):
        raise ValueError('Old flag or input already due')
    p.inactive(row)
    i = p.r.j.v.B+1+(b-p.r.j.v.BP)//p.r.j.v.poll.GRID
    assert p.fg.date(i)==b and b-row['last22'][0]==4096 and o-row['last23'][0]==16384
    assert row['last17'][0]==last<=row['last17'][1]<row['last17'][2]<at
    off = row['compa'][-1][0]
    active = bytearray(descriptors[n])
    motion = cadence(n,repeat,step)
    active[60:64] = motion['remaining'].to_bytes(4,'little')
    if repeat:
        active[1] |= 0x40
    expected = dict(n=n,pc=pc,sp=sp,memory=pin,commands=commands,txenabled=tx,received=reads,
        reads=reads,fifo=0,irq=0,enabled=1,skip=False,sticky=False,pending=0,mask=0x205,
        nextT=t,nextB=b,nextO=o,top=t-last-1,counter=(i-1)%391,ticks=0,samples=0,
        high=128,unused=0,tool=0x2a1,temperature=[190.,210.],bed=dict(channel=1,target=0,request=0),
        drive='46240000000000000001000100',neutral=True,xyz=[x,0,256],xy=[x,0,x,0],
        z=[256,256,0,0,0],queue=[slot(n),(n+5)%40,(n+5+size)%40,size],
        descriptorNow=active.hex(),successor=descriptors[n+1].hex(),following=descriptors[n+2].hex(),
        nextA=None,ocrA=((off-o)//64-1)%256,counter0=((at-o)//64)%256,flags=2*int(at>=off+16384),
        wrap=prior.WRAP,cleared=7308325,mask3=2,mask5=0,**motion)
    for k,value in expected.items():
        if row[k]!=value:
            raise ValueError(f'X{step} field {k}',row[k],value)
    if row['flags3']&3:
        raise ValueError('Timer3 compare or overflow pending')
    return dict(packet=packet,step=step,firstByte=first,repeat=repeat,**row)


def finish(history,earlier,stamps,old,start,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    initial = prior.finish(history,earlier,report)
    if sha256(('WAIT_RXNEXTCUT '+p.line(initial)+'\n').encode()).hexdigest()!=PIN:
        raise ValueError('Different NEXTCUT history')
    assert initial['extra'][-1]['at']==BASE and initial['extra'][-1]['step']==2340
    assert set(PINS)==set(CLOCKS)==set(HEADS)|set(CUTS) and set(PINS)<=stamps.keys()
    raw = table(old,start)
    rows = [verify(stamps[at],raw) for at in CUTS]
    heads = [verify(stamps[at],raw) for at in HEADS]
    assert [row['packet'] for row in rows]==list(range(84,98))
    assert tuple(row['step'] for row in rows)==STEPS
    assert heads[0]['at']==START<rows[0]['at'] and heads[0]['netE']==132
    assert rows[6]['firstByte']<p.fg.date(28934)<heads[1]['at']<rows[7]['at']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=PIN,table=TABLE,lines=[dict(n=n,**plan(n)) for n in raw],
                dispatchers=heads,cuts=rows[:7],extra=rows[7:])


def run(report,*args):
    images = {}
    def capture(at,raw):
        if at in (BASE,START):
            images[at] = raw
    history,earlier,stamps = observe(args,capture)
    return finish(history,earlier,stamps,images[BASE],images[START],report)


if __name__=='__main__':
    print('WAIT_RXHIGHCUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
