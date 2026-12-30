"""X44 #2995. Resume after B28543 and the next Timer3 wrap."""
from hashlib import sha256
from math import isqrt
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlatecut as prior, wait_rxcruiselease as lease

p = prior.p
TIMES = {6491105:33,6862605:38,6877687:38,6987121:39,7095525:41,7203085:42,
         7355838:44,7372862:44,7384573:44,7498170:45,7580564:46,7590407:46}
STOP = 7592108
PINS = {
    6491105:(0x36304,8687,'8e022d8890c1187e7d9e2d69de8bf548867871a98a228d275ff9ff088fc7ffc3'),
    6862605:(0x36304,8687,'918f83967850954ffd28646eaa9c8b48c85d14f548567152525daa6781a05184'),
    6877687:(0x278b4,8595,'d74b1e93da881504f71e82b2f1c793da18c04da70d26414b95a276ff5306c697'),
    6987121:(0x3bb86,8592,'5d11f4a38055e72082a6425c3b4368a04bac24338d09b40721d842db5192ab10'),
    7095525:(0x3bae8,8589,'8d65a1f41ad3b0bb079f511ea92f42c95adc51c113bfac86f1784544bb1fae5f'),
    7203085:(0x3baf6,8589,'a6a95d0f200e663241d7a6caa175a6dae358cd01c21ab796c193262681a5c8a4'),
    7355838:(0x36304,8687,'5521105424e2d53b4b19047c63ea8377c26f3bdfe5f5f1ac00ad657e3a48ed9e'),
    7372862:(0x33c7c,8551,'6aa318f45b60a93cc0650722942ef1c946cd37a544b18056c7a90e9f819e8a76'),
    7384573:(0xf1bc,8682,'f93e281b98ad331ada27a4f839ffd1158bf05b4db8077bfba91d029b66a15834'),
    7498170:(0x2457a,8609,'82a601a84feaf3d48f09e4791e20f32efb169f8d01ebc3892095fc36cf908fba'),
    7580564:(0xf668,8557,'4614525998c44cd5a7631f7d43bf939ed06c168333a90ff66bfd5ef66cf59b33'),
    7590407:(0x3bb1c,8589,'a47dd1ae9d32d3f67c9099a80390cd6608c236160a57cabbacfa2c4901e191e4'),
}
# Commands, UCSR0B, net E, advance, queue occupancy.
INPUTS = {
    6491105:(62,0x98,87,22,36),
    6862605:(64,0x98,102,20,33),
    6877687:(65,0x98,102,20,33),
    6987121:(66,0x98,108,20,33),
    7095525:(67,0x98,112,20,32),
    7203085:(68,0x98,117,20,32),
    7355838:(68,0x98,121,18,31),
    7372862:(68,0x98,122,18,31),
    7384573:(68,0xb8,122,17,31),
    7498170:(70,0x98,124,16,31),
    7580564:(70,0x98,127,16,31),
    7590407:(71,0x98,128,16,31),
}


def sample(cpu,pc,n):
    row = prior.sample(cpu,pc,n)
    at = row['at']
    if at in TIMES:
        from copy import deepcopy
        timer = deepcopy(cpu.t3)
        timer.advance(cpu.cy-cpu.epochs[3])
        clear = [a for a in timer.clears if a['bit']==1][-1]
        row.update(wrap=timer.events[1][-1]+cpu.epochs[3]-p.C,
                   cleared=clear['cycle']+cpu.epochs[3]-p.C,
                   flags3=timer.flags,mask3=cpu.mem[0x71],mask5=cpu.mem[0x73],
                   targets=[cpu.get(a,2) for a in (0x98,0x128)])
    return row


def observe(args):
    with patch.object(prior,'TIMES',prior.TIMES|TIMES):
        return p.observe(args,p.TIMES|prior.TIMES,STOP,sample)


LATECUT = 'fd3bf9769d35975f4bd8a90d678ee57639019e92f2d26a8fd902106a13e647b7'
TURN = 65536*lease.DIV
WRAP = lease.origin(lease.START[0])+TURN-p.C
HEADS = (6491105,6862605,7355838)
PRIMARY = (6877687,6987121,7095525,7203085,7372862,7498170,7580564)
EXTRA = (7384573,7590407)
# RX packet, completed X, first subsequent byte end, Timer1, compare B and overflow.
CLOCKS = {
    6491105:(75,1936,6510866,6491159,6492890,6505114),
    6862605:(77,2082,6879041,6862960,6865626,6865562),
    6877687:(77,2088,6879041,6878864,6877914,6881946),
    6987121:(78,2129,6988163,6988357,6988506,6996634),
    7095525:(79,2169,7096346,7096419,7099098,7111322),
    7203085:(80,2209,7204107,7204323,7205594,7209626),
    7355838:(81,2264,7387396,7356136,7357146,7357082),
    7372862:(81,2270,7387396,7373673,7373530,7373466),
    7384573:(81,2274,7387396,7385268,7385818,7389850),
    7498170:(82,2311,7498678,7499875,7500506,7504538),
    7580564:(83,2337,7590790,7582270,7582426,7586458),
    7590407:(83,2340,7590790,7591992,7590618,7602842),
}


def thermal(row):
    at = row['at']
    wrap = WRAP-TURN if at<WRAP else WRAP
    targets = [4296,4293] if at==HEADS[0] else [10719,10731]
    if (row['wrap']!=wrap or not wrap<=row['cleared']<at<wrap+TURN or row['flags3']&3
            or row['mask3']!=2 or row['mask5'] or row['targets']!=targets):
        raise ValueError('Different Timer3 epoch or active heater compares')
    if at in HEADS and (row['pc']!=0x36304 or row['sp']!=p.r.j.META[2]):
        raise ValueError('Expected return to the dispatcher')


def cadence(at):
    if type(at) is not int or at not in TIMES:
        raise ValueError('Unknown motion observation')
    x = CLOCKS[at][1]
    plan = p.r.grid.plan(TIMES[at])
    d = p.r.grid.DROP
    before = plan['exitEnergy']+(plan['last']-x)*d
    peak = plan['vmax']**2
    energy = min(peak,before-d)
    rate,completed = isqrt(energy),isqrt(min(peak,before))
    return dict(energy=energy,rate=rate,completed=completed,delay=31999999//(rate+completed)+1)


def later(row,earlier):
    """Check all differences to the settled cut for the same packet."""
    at = row['at']
    packet,x,first,t,b,o = CLOCKS[at]
    pc,sp,digest = PINS[at]
    commands,tx,net,lead,size = INPUTS[at]
    plan = p.r.grid.plan(TIMES[at])
    k = x-earlier['step']
    pos = x-1372
    i = p.r.j.v.B+1+(b-p.r.j.v.BP)//p.r.j.v.poll.GRID
    assert p.fg.date(i)==b and earlier['packet']==packet and earlier['firstByte']==first
    assert earlier['queue'][-1]==size and earlier['at']<at<min(first,t,b,o)
    expected = earlier|dict(at=at,step=x,pc=pc,sp=sp,memory=digest,commands=commands,txenabled=tx,
            lead=lead,netE=net,xyz=[pos,0,256],xy=[pos,0,pos,0],remaining=earlier['remaining']-k,
            phase=(earlier['phase']-k*plan['de'])%plan['dx'],counter=(i-1)%391,
            nextT=t,nextB=b,nextO=o,counter0=((at-o)//64)%256,**cadence(at))
    if packet==81:
        # The decrease in advance is still outstanding. It has not moved E physically.
        assert k==4 and lead==earlier['lead']-1 and net==earlier['netE']
        expected.update(pending=0xffff,flags=2,last17=[7382285,7382351,7384571],
                        last22=[7381722,7381745,7381828],last23=[7373466,7373467,7373547])
    else:
        assert packet==83 and k==3 and lead==earlier['lead'] and net==earlier['netE']+1
        assert earlier['at']<p.fg.date(28739)<at and earlier['phase']<k*plan['de']
        due = 7591962
        expected.update(ticks=0x100,mask=0x207,nextA=due,ocrA=((due-o)//64-1)%256,
                        compa=[earlier['compa'][-1],[7589402,7589402,7589633]],
                        last17=[7588605,7588605,7590406],last22=[7586522,7586573,7586656],
                        last23=[7586458,7586492,7586572])
    expected.update(last=expected['last17'][0],top=t-expected['last17'][0]-1)
    result = dict(step=x,packet=packet,firstByte=first,**row)
    if expected!=result:
        raise ValueError('Different later state',sorted(k for k in expected if result.get(k)!=expected[k]))
    return result


def falling(row):
    """N44 stores the short falling-profile sentinel in place of a numeric horizon."""
    at = row['at']
    packet,x,first,t,b,o = CLOCKS[at]
    pc,sp,digest = PINS[at]
    commands,tx,net,lead,size = INPUTS[at]
    plan = p.r.grid.plan(44)
    remaining = plan['last']-x
    done = plan['dx']-remaining
    pos = x-1372
    i = p.r.j.v.B+1+(b-p.r.j.v.BP)//p.r.j.v.poll.GRID
    assert packet==81 and plan['stable'] and 0<done<plan['dx'] and at<min(t,b,o,first)
    assert plan['exitEnergy']+plan['dx']*p.r.grid.DROP==p.r.grid.plan(43)['exitEnergy']
    assert p.fg.date(i)==b and b-row['last22'][0]==4096 and o-row['last23'][0]==16384
    assert row['last']==row['last17'][0]<=row['last17'][1]<row['last17'][2]<at
    base = sum(p.r.grid.plan(j)['de'] for j in range(16,44))
    assert 4+base+(done*plan['de']+plan['dx']-1)//plan['dx']+lead==net
    expected = dict(n=44,pc=pc,sp=sp,memory=digest,received=1520,reads=1520,fifo=0,commands=commands,
        txenabled=tx,irq=0,enabled=1,skip=False,sticky=False,lead=lead,pending=0,netE=net,
        nextT=t,nextB=b,nextO=o,top=t-row['last']-1,counter=(i-1)%391,ticks=0,samples=0,
        high=128,unused=0,tool=0x2a1,temperature=[190.,210.],bed=dict(channel=1,target=0,request=0),
        drive='46240000000000000001000100',neutral=True,xyz=[pos,0,256],xy=[pos,0,pos,0],
        z=[256,256,0,0,0],unchanged=True,nextSame=True,queue=[p.r.slot(44),9,0,size],
        remaining=remaining,phase=(-done*plan['de'])%plan['dx'],reserve=plan['exitEnergy'],
        braking=0,horizon=0xffffffff)
    for k,v in expected.items():
        if row[k]!=v:
            raise ValueError(f'Unexpected falling-profile field {k}')
    return dict(step=x,packet=packet,firstByte=first,**row)


def verify(row,earlier=None):
    at = row['at']
    if at not in TIMES or (at in EXTRA)!=(earlier is not None):
        raise ValueError('Missing or unexpected earlier state')
    if at not in HEADS and not row['last17'][-1]<at<=row['last17'][-1]+5:
        raise ValueError('Missing post-Timer1 opening')
    thermal(row)
    if earlier is not None:
        return later(row,earlier)
    packet,*clock = CLOCKS[at]
    result = falling(row) if packet==81 else p.state(row,PINS[at],clock,TIMES[at],packet,INPUTS[at])
    p.inactive(row)
    off = row['compa'][-1][0]
    o = row['nextO']
    if (at>=min(o,row['nextB']) or row['counter0']!=((at-o)//64)%256
            or row['ocrA']!=((off-o)//64-1)%256 or row['nextA'] is not None
            or row['flags']!=2*int(at>=off+16384)):
        raise ValueError('Different Timer0 position')
    if any(row[k]!=v for k,v in cadence(at).items()):
        raise ValueError('Different cap or deceleration')
    return result


def finish(history,stamps,report):
    old = set(p.TIMES)|set(prior.TIMES)
    if set(stamps)!=old|set(TIMES):
        raise ValueError('Incomplete state history')
    initial = prior.finish(history,{at:stamps[at] for at in old},report)
    if sha256(('WAIT_RXLATECUT '+p.line(initial)+'\n').encode()).hexdigest()!=LATECUT:
        raise ValueError('Different earlier observations')
    heads = [verify(stamps[at]) for at in HEADS]
    cuts = [verify(stamps[at]) for at in PRIMARY]
    extra = [verify(stamps[at],cuts[CLOCKS[at][0]-77]) for at in EXTRA]
    assert [r['packet'] for r in cuts]==list(range(77,84))
    assert heads[0]['at']<=initial['through']<heads[1]['at']<WRAP<heads[2]['at']
    assert [r['counter'] for r in heads]==[320,20,140]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=LATECUT,wrap=WRAP,dispatchers=heads,cuts=cuts,extra=extra)


if __name__=='__main__':
    report,*args = [Path(f).resolve() for f in sys.argv[1:]]
    history,stamps = observe(args)
    print('WAIT_RXNEXTCUT',p.line(finish(history,stamps,report)))
