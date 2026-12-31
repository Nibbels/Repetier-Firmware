"""X44 #2995. Joint reads during N256 and N257 on the 500 ms branch."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkidlepeak as peak, wait_rxforkidleuprx as early
from joint import wait_rxforkidlerx as prefix

rank,tr,mt=peak.rank,early.tr,early.mt
rx,v=tr.rx,tr.v
PINS={'FORKIDLEUPRX':'1bd1ffd62718e85a6e24f8f4df5d053ec6ef42e0a24e47a2af484d4088b89197',
      'FORKIDLEPEAK':'7e74b9ed2c94a9ef314e141cb56fd47ede2c6ecd3e18d1744584aa2d98f37617',
      **peak.PINS,'FORKGRID':rank.PINS['FORKGRID']}


def advance(row,steps,paths,clock,front):
    if (row['mask']!=517 or row['pending'] or row['nextA'] is not None
            or row['active0'] or row['curve']!='narrow'):
        raise ValueError('Different Timer0 or foreground input')
    lag=clock['heavy']+front[0]+6
    own=max(q['full'] for q in paths.values())
    wall=mt.timer.service.service(own,14700,row['packet']==256)
    flag=row['nextT']
    periods=[]
    for step in steps:
        spans=[mt.timer.interval(paths[k],step['period'],lag,wall) for k in step['kinds']]
        low=min(r[0] for r in spans)
        periods.append(low)
        flag+=low
    if flag<=row['through']:
        raise ValueError('Additional Timer1 possible')
    return dict(lag=lag,wall=wall,periods=periods,excluded=flag,margin=flag-row['through'])


def paired(row,paths,clock):
    """Assume no second start up to the first possible lost enable.
    Bound from the first pulse through the comparison on the same step.
    """
    if set(paths)!={'bothOld','bothNew','plain'} or row['packet']!=256:
        raise ValueError('Expected simultaneous base and advance')
    response=clock['service']
    if (response['compa']>mt.DELAY or mt.distance('pulse')[0]<rx.GAP
            or set(mt.e.chain(False,d)[0] for d in range(256))!={0,1,2}):
        raise ValueError('Unbound COMPA rearm')
    owners=[paths[k] for k in ('bothOld','bothNew')]
    first=row['nextT']+min(q['read'][0] for q in owners)-4
    if first-row['compa'][-1][-1]<rx.GAP:
        raise ValueError('Old A can interfere')
    check=peak.m.h.level.fast.double(paths,response,clock['heavy'],85)
    if check['cap']>=rx.GAP or check['cap']+response['compb']>=4096:
        raise ValueError('Multiple charges before advance')
    return dict(first=first,fee=early.PULSE,end=row['through']+1,**check)


def check(row,steps,all_paths,front):
    paths={k:all_paths[k] for r in steps for k in r['kinds']}
    cal,clock=tr.window(row,row['through'],paths,front)
    timer=advance(row,steps,paths,clock,front)
    if row['packet']==256:
        active=paired(row,paths,clock)
        proof=early.reads(row,cal,clock,clock['wide'],active)
    else:
        if set(paths)!={'plain'} or row['packet']!=257:
            raise ValueError('Unexpected COMPA owner')
        active=None
        proof=prefix.reads(row['firstByte'],22,cal,clock['service']|dict(wide=clock['wide']))
    return dict(first=row['firstByte'],through=row['through'],clock=clock,
                timer=timer,active=active,**proof)


def run(traces,*inputs):
    result,graph,fg,grid=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and graph['cases']==156 and fg['arbitraryExtra']==6
    assert result['packets']==[254,255] and (rx.p.TAIL,rx.GAP)==(1919,2470)
    assert (tr.s.TX,v.RX,v.FRAME,v.READ,early.OFF,early.PULSE)==(84,82,640,33,145,231)
    assert mt.e.A['off'][2]==early.OFF and mt.e.A['pulse'][2]==early.PULSE
    front=[p+6 for p in fg['narrow']]
    trace=v.host.actual.load(traces/'pause-500.json',v.host.actual.PINS[500][0])
    output={}
    previous=result['through']
    for packet,keys in peak.SPANS.items():
        row=fg['branches']['500']['cuts'][str(packet)]
        steps=graph['steps'][str(packet)]
        assert steps==[peak.step(k) for k in keys]
        n,z,t,last,*_=grid['branches']['500']['windows'][packet-244]
        assert n==z==packet and t==row['firstByte'] and last==t+21*v.FRAME
        assert previous<row['at']<t and row['through']==last+rx.p.TAIL
        proof=check(row,steps,graph['paths'],front)
        measured=tr.review(trace,t,22,proof['byRun'],4974+(packet-238)*22)
        output[packet]=dict(observed=measured,**proof)
        previous=proof['through']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=[256,257],bytes=44,through=previous,windows=output)


if __name__=='__main__':
    print('WAIT_RXFORKIDLEPEAKRX',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
