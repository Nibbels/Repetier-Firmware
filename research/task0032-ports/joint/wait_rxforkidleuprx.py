"""X44 #2995. Separate the new COMPA trains during N254 and N255 at 500 ms."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkidleup as up, wait_rxforkmovetime as mt, wait_rxforktrain as tr

rank,s,v,rx=tr.rank,tr.s,tr.v,tr.rx
PINS={'FORKIDLEARM':'4d0eec59620de5e46b6dbe851926eb8e428c9fd9b25ef1b217d77266bf822d61',
      'FORKIDLEUP':'e87d1d2a6c1ea7df0dd5553e904de783c6af75314f0a5b3df397112b2ae9e70c',
      **up.PINS,'FORKGRID':rank.PINS['FORKGRID']}
TAIL=rx.p.TAIL
OFF,PULSE=mt.COST['off'],mt.COST['pulse']


def spacing(period,after,delay,next_read,clock):
    """From TCNT1 to the end of the first TCNT0 sample. No prior A is live."""
    horizon=1900
    if (horizon+clock['service']['compb']>=s.poll.GRID
            or horizon+clock['service']['overflow']>=s.poll.WRAP
            or clock['heavy']>339 or delay!=clock['service']['compa']):
        raise ValueError('Different Timer0 envelope')
    serial=(4+horizon//v.FRAME)*(s.TX+v.RX)
    work=after+serial+339+80
    if work>=horizon:
        raise ValueError('Cannot reach first TCNT0 sample')
    limits=mt.charges(delay)
    # From TCNT1 to the next T1 flag, round down by four clocks.
    gap=period-4-work
    margin=gap-limits['off']
    # Drop four more clocks from T1 admission to the next A sample.
    restart=margin+next_read-4+OFF
    if margin<=0 or restart<rx.GAP or limits['rearm']['pulse'][0]<rx.GAP:
        raise ValueError('Possible COMPA overlap')
    return dict(sample=work,untilTimer=gap,off=limits['off'],margin=margin,restart=restart)


def booking(row,steps,paths,clock):
    delay=clock['service']['compa']
    if row['packet']==254:
        ready=row['nextA']
        if (row['mask']!=519 or type(ready) is not int or row['pending'] or
                steps[0]['kinds']!=['plain'] or len(steps)!=1 or
                ready-row['compa'][-1][1]<rx.GAP or not row['at']<ready):
            raise ValueError('Expected an outstanding stop')
        end=ready+delay+OFF
        if end>=row['nextT']:
            raise ValueError('Possible COMPA overlap at X8171')
        return dict(first=ready,end=end,fee=OFF)
    lead,base=steps
    if (row['nextA'] is not None or row['mask']!=517 or row['pending'] or
            lead['kinds']!=['leadOld','leadNew'] or base['kinds']!=['baseOld','baseNew']):
        raise ValueError('Unexpected COMPA sequence')
    owners=[paths[k] for k in lead['kinds']]
    first=row['nextT']+min(q['read'][0] for q in owners)-4
    if first-row['compa'][-1][-1]<rx.GAP:
        raise ValueError('Possible old cooldown')
    after=max(q['read'][1]-q['anchor'][0] for q in owners)
    following=min(paths[k]['read'][0] for k in base['kinds'])
    return dict(first=first,end=row['through']+1,fee=PULSE,
                **spacing(lead['period'],after,delay,following,clock))


def timers(row,steps,paths,clock,front):
    # Bound one Timer1 at a time, stopping at the first possible breach.
    # No previous A survives. Charge even the owner's complete pulse and stop.
    cap=6700
    lag=clock['heavy']+front[0]+6
    own=max(q['full'] for q in paths.values())
    wall=own+s.jobs(cap,clock['heavy'])+(PULSE+OFF if row['packet']==255 else 0)
    if wall>=cap or min(q['period'] for q in steps)<3000:
        raise ValueError('Unproved Timer1 completion or long path')
    flag=row['nextT']
    periods=[]
    for step in steps:
        spans=[mt.timer.interval(paths[k],step['period'],lag,wall) for k in step['kinds']]
        low=min(r[0] for r in spans)
        if lag+wall+TAIL-v.READ>=low:
            raise ValueError('Old and new Timer1 possible in a read interval')
        periods.append(low)
        flag+=low
    if flag<=row['through']:
        raise ValueError('Unpriced step')
    return dict(lag=lag,wall=wall,periods=periods,excluded=flag,margin=flag-row['through'])


def reads(row,cal,clock,prices,active):
    if (len(prices)!=6 or prices!=sorted(prices) or active['fee'] not in (OFF,PULSE)
            or active['first']>=active['end'] or TAIL-v.READ+PULSE>=rx.GAP):
        raise ValueError('Missing service prices or second A possible')
    peaks=[0,0,0]
    by_a=[0,0,0]
    count=0
    for i in range(22):
        t=row['firstByte']+i*v.FRAME
        for k in range(min(3,22-i)):
            deadline=rank.prev.rank(k)
            end=t+deadline-v.READ
            extra=tr.eligible(t,end,cal,clock['service'])
            m=k+len(extra)
            base=s.TX+v.READ+k*v.RX+sum(p for _,p in extra)
            peak=base+prices[m]
            if end>=active['first'] and t<active['end']:
                peak=max(peak,base+active['fee']+prices[m+1])
                by_a[k]=max(by_a[k],peak)
            if peak>deadline:
                raise ValueError('Conditional read outside deadline',i,k,peak)
            peaks[k]=max(peaks[k],peak)
            count+=1
    return dict(byRun=peaks,withA=by_a,cases=count)


def check(row,steps,all_paths,front):
    paths={k:all_paths[k] for r in steps for k in r['kinds']}
    cal,clock=tr.window(row,row['through'],paths,front)
    assert max(p for _,_,p in cal[1])==80 and row['curve']=='narrow' and not row['active0']
    assert (s.TX,v.RX,v.FRAME,v.READ,OFF,PULSE)==(84,82,640,33,145,231)
    assert mt.e.A['off'][2]==OFF and mt.e.A['pulse'][2]==PULSE
    active=booking(row,steps,paths,clock)
    time=timers(row,steps,paths,clock,front)
    prices=rx.costs(paths,front,False)
    proof=reads(row,cal,clock,prices,active)
    return dict(first=row['firstByte'],through=row['through'],clock=clock,active=active,
                timer=time,single=prices,**proof)


def run(traces,*inputs):
    result,graph,fg,grid=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and graph['cases']==72 and fg['arbitraryExtra']==6
    assert result['packets']==[253,253] and (TAIL,rx.GAP)==(1919,2470)
    front=[p+6 for p in fg['narrow']]
    trace=v.host.actual.load(traces/'pause-500.json',v.host.actual.PINS[500][0])
    output={}
    previous=result['through']
    for packet,keys in up.SPANS.items():
        row=fg['branches']['500']['cuts'][str(packet)]
        steps=graph['steps'][str(packet)]
        assert steps==[up.step(k) for k in keys]
        n,z,t,last,*_=grid['branches']['500']['windows'][packet-244]
        assert n==z==packet and t==row['firstByte'] and last==t+21*v.FRAME
        assert previous<row['at']<t and row['through']==last+TAIL
        proof=check(row,steps,graph['paths'],front)
        measured=tr.review(trace,t,22,proof['byRun'],4974+(packet-238)*22)
        output[packet]=dict(observed=measured,**proof)
        previous=proof['through']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=[254,255],bytes=44,through=previous,windows=output)


if __name__=='__main__':
    print('WAIT_RXFORKIDLEUPRX',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
