"""X44 #2995. RX around both positive accelerations at 275 ms, including carry B33864."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkrise as rise, wait_rxforkidleuprx as early
from joint import wait_rxforkidlerx as prefix

rank,tr,mt=rise.rank,early.tr,early.mt
rx,v,s=tr.rx,tr.v,tr.s
PINS={'FORKRISE':'397b98b3385623de5b94747950dc1f30227af28fb7d1690005e38a0641690515',
      **rise.PINS,'FORKGRID':rank.PINS['FORKGRID'],'BRAKETX':rank.PINS['BRAKETX']}


def carry(row,front):
    if (row['mask']!=517 or row['pending'] or row['nextA'] is not None
            or row['curve']!='narrow' or row['posts'] or row['sticky'] or row['fifo']
            or row['irq'] or not row['enabled'] or row['skip']):
        raise ValueError('Different starting state')
    if row['packet']!=259:
        if row['active0'] or row['flags']&row['mask']:
            raise ValueError('Unpriced Timer0 input')
        return row,None
    at=row['at']
    due=row['nextB']
    b,o=rank.grid.calendar(due,at)
    if (row['active0']!=[['B',due]] or row['flags']&row['mask']!=4
            or b!=[(33864,due,270)] or o or not due<at):
        raise ValueError('Missing B33864')
    finish=at+s.TX+front[0]+270
    if (finish-due>rank.SERVICE[0] or finish-due>=s.poll.WRITE or
            due+s.poll.GRID-finish<=s.poll.WARM or
            finish>=min(row['firstByte'],row['nextT'],row['nextO'],due+s.poll.GRID)):
        raise ValueError('Old B may reach the next service')
    # Keep the actual cut. Remove only the already charged B request from
    # the calendar for new flags. No new foreground state is assumed.
    return row|dict(nextB=due+s.poll.GRID,active0=[],flags=row['flags']&~4),dict(
        flag=due,finish=finish,margin=row['firstByte']-finish)


def timers(row,steps,paths,clock,front):
    cap=6000
    count=sum(bool(q['action']) for q in steps)
    if (count>1 or clock['heavy']>339 or any(q['period']<3000 for q in steps)
            or clock['service']['compa']>mt.DELAY):
        raise ValueError('Different timer or A group')
    # One possible new group in the whole packet. Count its complete service
    # in each Timer1 budget even if the enabling Compare comes on a later step.
    lag=max(clock['heavy'],early.PULSE,85,s.TX,v.RX)+front[0]+6
    own=max(q['full'] for q in paths.values())
    wall=own+s.jobs(cap,clock['heavy'])+count*(early.PULSE+early.OFF)
    if wall>=cap:
        raise ValueError('Unbounded Timer1')
    f=row['nextT']
    intervals=[]
    group=None
    for step in steps:
        owners=[paths[k] for k in step['kinds']]
        low=min(mt.timer.interval(q,step['period'],lag,wall)[0] for q in owners)
        if lag+wall+early.TAIL-v.READ>=low:
            raise ValueError('Two Timer1 services may affect the same run')
        if step['action']:
            earliest=f+min(q['read'][0] for q in owners)-4
            bound=mt.charges(clock['service']['compa'])
            if earliest-row['compa'][-1][-1]<rx.GAP or bound['rearm']['pulse'][0]<rx.GAP:
                raise ValueError('Unpriced earlier A or short rearm')
            group=dict(first=earliest,end=row['through']+1,fee=early.PULSE,off=bound['off'])
            if step['action']=='base':
                # In X8207 the TCNT0 sample precedes the TCNT1 anchor.
                if (max(q['read'][1] for q in owners)>=min(q['anchor'][0] for q in owners)
                        or step['period']-4<=bound['off']):
                    raise ValueError('Earlier A may still reach X8208')
                group['beforeNext']=step['period']-4-bound['off']
            elif step['action']!='lead' or step is not steps[-1]:
                raise ValueError('Another arm may interfere')
        intervals.append(low)
        f+=low
    if f<=row['through']:
        raise ValueError('Additional Timer1 possible')
    return dict(lag=lag,wall=wall,intervals=intervals,excluded=f,margin=f-row['through'],
                separation=min(intervals)-lag-wall-early.TAIL+v.READ,active=group)


def check(row,steps,curves,front):
    paths={k:curves[k] for step in steps for k in step['kinds']}
    settled,old=carry(row,front)
    cal,clock=tr.window(settled,row['through'],paths,front)
    assert max(p for _,_,p in cal[1])==80
    timer=timers(row,steps,paths,clock,front)
    single=rx.costs(paths,front,False)
    if timer['active']:
        proof=early.reads(row,cal,clock,single,timer['active'])
    else:
        proof=prefix.reads(row['firstByte'],22,cal,clock['service']|dict(wide=single))
    return dict(first=row['firstByte'],through=row['through'],carry=old,clock=clock,
                timer=timer,single=single,**proof)


def run(traces,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected FORKRISE, FORKFGSPAN, FORKMODES, FORKGRID and BRAKETX')
    paths,fg,projection,grid,tx=rank.prior.load(PINS,inputs)
    assert (s.TX,v.RX,v.FRAME,v.READ,early.OFF,early.PULSE)==(84,82,640,33,145,231)
    assert tx['graph']['prices']==[61,74,78,84] and (early.TAIL,rx.GAP)==(1919,2470)
    assert paths['cases']==168 and fg['arbitraryExtra']==6
    front=[p+6 for p in fg['narrow']]
    trace=v.host.actual.load(traces/'pause-275.json',v.host.actual.PINS[275][0])
    calendar={r[0]:r for r in grid['branches']['275']['windows']}
    packets={}
    for n,(slot,ks) in rise.SPANS.items():
        key=str(n)
        row=fg['branches']['275']['cuts'][key]
        steps=paths['steps'][key]
        assert steps==[rise.step(slot,k) for k in ks]
        assert projection['branches']['275']['packets'][key]['kind']=='variable'
        assert calendar[n][:4]==[n,n,row['firstByte'],row['through']-early.TAIL]
        assert row['through']==row['firstByte']+21*v.FRAME+early.TAIL
        proof=check(row,steps,paths['paths'][str(slot)],front)
        measured=tr.review(trace,row['firstByte'],22,proof['byRun'],68+22*(n-15))
        packets[n]=dict(observed=measured,**proof)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                pause=275,packets=packets,bytes=22*len(packets))


if __name__=='__main__':
    print('WAIT_RXFORKRISERX',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
