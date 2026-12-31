"""X44 #2995. Partition the 46 remaining windows at 200 and 275 ms by cadence and E service."""
from math import isqrt
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkclear as clear, wait_rxforkmove as m

v,rank=clear.v,clear.rank
PINS={k:clear.PINS[k] for k in ('FORKFGSPAN','FORKGRID','FORKZ')}|{
    'FORKCLEAR':'21cb2257d1354935ebfccead10944750b525b13e5c79e2a1b0932ccdbce1e4e5'}
START={200:258,275:244}
# Conditional bound used in the earlier movement proof. A new path must
# separately demonstrate this anchor or use its own smaller bound.
PREFIX=568


def slot(row,ms,lines,second=False):
    n=row['n']+int(second)
    raw=bytes.fromhex(row['successor' if second else 'descriptorNow'])
    dx,dy,dz,de=struct.unpack_from('<IIII',raw,4)
    limit,_,half,vmax,start,exit_rate,gain,left,task=struct.unpack_from('<IIIHHHHIB',raw,40)
    packet=m.fork.line(ms,n)
    lo,hi=(u+1372 for u in lines[packet-15:packet-13])
    if (len(raw)!=65 or raw[0] not in (143,207) or raw[1:4]!=bytes((0,0,159))
            or task or dy or dz or dx!=hi-lo or dx not in (30,31) or de not in (3,4)
            or gain!={30:152,31:147}[dx] or 2*half!=m.D or not 0<left<=dx
            or left!=(dx if second else hi-row['step'])):
        raise ValueError('Different queued geometry')
    # A non-grid lookahead union is not a published exit energy.
    if raw[0]==143:
        if exit_rate:
            raise ValueError('Expected stationary boundary')
        limit=0
    return dict(n=n,first=lo+1,last=hi,dx=dx,de=de,gain=gain,vmax=vmax,
                reserve=limit,left=left,start=start)


def credit(rate,gain,lead,direction,base):
    """Assume any preceding positive base in the forward direction has run
    before a fractional decrement. Check the direction threshold separately.
    """
    if direction not in (-1,1) or not 0<=rate<=6080 or gain not in (147,152):
        raise ValueError('Unexpected lead input')
    whole,rest=divmod(rate*gain,65536)
    target=whole+int(bool(rest) and whole<lead and (not base or direction==1))
    net=int(base)+target-lead
    if net==0:
        if base:
            raise ValueError('Unpriced cancellation')
        return target,'none',[]
    if net*direction<0 and abs(net)==1:
        return target,'deferred',[]
    if net==1 and direction==1:
        return target,'base' if base else 'advance',[231,145]
    if net<0 and direction==-1 and not base and net>=-2:
        return target,'reverse',[231]*(-net)+[145]
    if net==2 and direction==-1 and base:
        return target,'turn',[180,231,231,145]
    raise ValueError('Unexpected E or direction combination')


def arm(energy,maximum,reserve,left):
    """Next interior arm using the unchanged grid and the braking ceiling."""
    if left<=1 or not 0<=energy<=maximum**2:
        raise ValueError('Not an interior step')
    q=min(maximum**2,energy+m.D,reserve+(left-2)*m.D)
    if abs(q-energy)>m.D:
        raise ValueError('Outside the braking corridor')
    return q


def project(row,ms,lines):
    cur=slot(row,ms,lines)
    t,end=row['nextT'],row['through']
    lead,energy,left=row['lead'],row['energy'],cur['left']
    rate=row['rate']
    direction=1 if row['drive']==m.turn.DRIVE else -1
    assert row['drive']==m.turn.DRIVE[:18]+('01' if direction==1 else 'ff')+m.turn.DRIVE[20:]
    assert row['queue'][0]==m.slot(cur['n']) and row['minimum']>=3
    assert row['phase']==left*cur['de']%cur['dx'] and row['remaining']==left
    assert row['reserve']==cur['reserve'] and row['entryRate']==cur['vmax']
    assert rate==isqrt(energy) and row['delay']==31999999//(rate+row['completed'])+1
    assert row['horizon'] in (((cur['vmax']**2-1)//m.D)+1,0xffffffff)
    assert row['curve']=='narrow' and row['neutral'] and not row['pending'] and not row['sticky']
    assert row['mask']==517+2*int(row['nextA'] is not None)
    if row['nextA'] is not None:
        assert row['at']<row['nextA'] and row['nextA']+1251+145<t
        assert row['compa'][-1][-1]-row['compa'][-1][1]==231
    fixed=(rate==row['completed']==cur['vmax'] and energy==cur['reserve']==rate**2)
    if fixed:
        assert not row['braking'] and direction==1 and row['nextA'] is None
    actions=[145] if row['nextA'] is not None else []
    steps=[]
    while t<=end:
        k=cur['last']-left+1
        assert k==row['step']+len(steps)+1 and k<=cur['last']
        base=(left*cur['de'])%cur['dx']<cur['de']
        join=left==1
        before=lead
        if join and fixed:
            cur=slot(row,ms,lines,True)
            assert not base and k+1==cur['first'] and cur['vmax']==rate and cur['reserve']==energy
            left=cur['left']
            q=energy
        elif join:
            # At X8199 an actual stationary finish uses the return delay
            # 1000, not the stale period in RAM. RX has already returned.
            assert ms==275 and k==8199 and not rate and not cur['reserve'] and not base
            q=0
            left=0
        else:
            q=arm(energy,cur['vmax'],cur['reserve'],left)
            left-=1
        lead,action,charges=credit(rate,cur['gain'],lead,direction,base)
        if fixed:
            assert lead==before and q==energy
        den=rate+isqrt(q)
        period=31999999//den+1 if den else 1000
        steps.append(dict(x=k,rate=rate,energy=energy,nextEnergy=q,period=period,earliest=t,
                          lead=lead,base=base,join=join,action=action,
                          fractional=(rate*cur['gain'])//65536<before))
        if action!='none':
            assert not charges or not actions
            actions.extend(charges)
        t+=period+PREFIX
        rate,energy=isqrt(q),q
    if len(steps)>5 or not t>end:
        raise ValueError('Unexpected window length')
    return dict(at=row['at'],firstByte=row['firstByte'],through=end,nextT=row['nextT'],
                direction=direction,fixed=fixed,steps=steps,excluded=t,margin=t-end,
                inherited=row['nextA'],chain=actions,active0=row['active0'])


def observe(trace,r):
    """Distinguish a possible complete A chain from its measured prefix."""
    start,end=r['at'],r['through']
    events=[[f-v.C,s-v.C,e-s] for f,s,e in trace['rows']['21'] if start<=f-v.C<=end]
    timers=[f-v.C for f,_,_ in trace['rows']['17'] if start<=f-v.C<=end]
    if ([e[2] for e in events]!=r['chain'][:len(events)] or len(timers)>len(r['steps'])
            or any(t<step['earliest'] for t,step in zip(timers,r['steps']))):
        raise ValueError('Measured A prefix or Timer1 dates outside projection')
    return dict(compa=events,timer1=timers)


def run(traces,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected FORKFGSPAN, FORKGRID, FORKZ and FORKCLEAR')
    starts,calendar,heights,clearance=rank.prior.load(PINS,inputs)
    assert clearance['pause']==275 and set(map(int,clearance['packets']))==set(clear.PACKETS)
    lines=m.fork.job.moves()
    branches={}
    for ms,first in START.items():
        key=str(ms)
        changes=heights['branches'][key]['changes']
        trace=v.host.actual.load(traces/f'pause-{ms}.json',v.host.actual.PINS[ms][0])
        windows={w[0]:w for w in calendar['branches'][key]['windows']}
        results={}
        for n in range(first,274):
            row=starts['branches'][key]['cuts'][str(n)]
            level=(-6 if ms==200 else -5)+sum(c['packet']<n for c in changes)
            assert row['packet']==n and row['z'][-1]==level
            assert windows[n][:4]==[n,n,row['firstByte'],row['through']-1919]
            r=project(row,ms,lines)
            if ms==275 and n in clear.PACKETS:
                c=clearance['packets'][str(n)]
                assert c['nextT']==r['nextT'] and c['returnMargin']>0
                kind='clear'
            else:
                kind='constant' if r['fixed'] else 'variable'
            results[n]=r|dict(kind=kind,observed=observe(trace,r))
        groups={kind:[n for n,r in results.items() if r['kind']==kind] for kind in ('constant','variable','clear')}
        branches[ms]=dict(groups=groups,packets=results)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,pathProof=False,prefix=PREFIX,branches=branches)


if __name__=='__main__':
    print('WAIT_RXFORKMODES',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
