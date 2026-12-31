"""X44 #2995. N269 at 275 ms allowing temperature service from entry."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforklater as later, wait_rxrastertail as tail

flat,v=later.flat,later.v
tx=flat.tr.s.TX
PINS={k:later.PINS[k] for k in ('FORKFGSPAN','FORKMOREMOVE')}


def separate(period,after,front,calendar,service):
    """From the old Timer1 anchor until RX selection or a fresh Timer1, rank zero."""
    b,o=calendar
    cap=period-4
    if (cap<=0 or after<=0 or front<=0 or not b or not o or
            cap+service['compb']>=8192 or cap+service['overflow']>=16384):
        raise ValueError('Unverified Timer0 multiplicities')
    for group,gap in ((b,4096),(o,16384)):
        if any(z[1]-a[1]!=gap for a,z in zip(group,group[1:])):
            raise ValueError('Different Timer0 stride')
    # One booking only. Even count the entire pulse and OFF after the anchor.
    uart=tail.serial(cap)
    work=after+front+231+145+uart+2*max(p for _,_,p in b)+max(p for _,_,p in o)
    if work>=cap:
        raise ValueError('A returning Timer1 may be followed by a fresh one')
    return dict(cap=cap,work=work,margin=cap-work,uart=uart)


def split(t,first,lag,second,paths,front):
    """Three displacements. At least one must precede any fresh Timer1."""
    # Either the cut is in a UART vector with foreground from RETI, or
    # the cut in foreground itself costs six ticks. A/B/O already count.
    if not first+lag<t or second<=t+tx+front[0]:
        raise ValueError('Fresh Timer1 before the first displacement is possible')
    returning=max(flat.rx.charge(3,front,q,None) for q in paths.values())
    fresh=max(front[j]+q['fresh'][3-j] for q in paths.values() for j in (1,2,3))
    return max(returning,fresh,front[3])


def edges(before,row,after):
    """The first byte starts a new run. The last one's tail ends before N270."""
    for a,b in ((before,row),(row,after)):
        if (a['packet']+1!=b['packet'] or a['reads']+flat.size(a['packet'])!=b['reads']
                or a['through']>=min(b['at'],b['firstByte']-v.FRAME)):
            raise ValueError('Continuation, missing byte or overlapping cut')


def check(row,motion,curves,front):
    count=flat.size(269)
    if (row['packet']!=269 or row['reads']!=row['received'] or row['reads']!=later.offset(269)
            or row['fifo'] or row['sticky'] or row['irq'] or not row['enabled'] or row['skip']
            or row['active0'] or row['nextA'] is not None or row['pending'] or row['posts']!=[34017]
            or row['ticks']!=257 or row['bed']!=dict(channel=1,target=0,request=0)
            or row['queue'][-1]<=len(motion['steps'])
            or row['through']+flat.fg.f.grid.t.B_MAX>=min(row['guards'])
            or not row['at']<row['firstByte']<row['nextT']
            or row['through']!=row['firstByte']+(count-1)*v.FRAME+1919):
        raise ValueError('Unexpected packet, pending service or foreground profile')
    first=motion['first']
    if (any(row[k]!=motion[k] for k in ('at','nextT','nextA','firstByte','through'))
            or motion['excluded']<=row['through'] or motion['positive']!=[first]
            or first!=row['step']+1 or motion['level']!=row['z'][-1] or motion['needsZTiming']
            or motion['joins'] or motion['reverse'] is not None):
        raise ValueError('Different motion or additional COMPA booking')
    paths={k:curves[k] for step in motion['steps'] for k in step['kinds']}
    period,=set(motion['period'])
    steps=motion['steps']
    if ([s['x'] for s in steps]!=list(range(first,motion['stop']))
            or len(steps)<2 or motion['period']!=[period]*len(steps)
            or set(motion['times'])!={str(s['x']) for s in steps}):
        raise ValueError('Missing or additional Timer1 step')
    flag=row['nextT']
    for step in steps:
        span=motion['times'][str(step['x'])]
        anchor=min(paths[k]['anchor'][0] for k in step['kinds'])
        if step['period']!=period or span['flag']!=flag or span['low']!=anchor+period-4:
            raise ValueError('Different Timer1 period, anchor or date')
        flag+=span['low']
    if flag!=motion['excluded']:
        raise ValueError('Unpriced Timer1 continuation')
    second=motion['times'][str(first+1)]['flag']
    calendar=flat.dates(row)
    clock=flat.envelope(row,calendar,paths,front,motion['lag'])
    jobs=flat.classes(row,motion,paths,front,clock)
    if set(jobs)!={0,231,145}:
        raise ValueError('Expected a positive pulse and OFF')
    gap=separate(period,max(q['afterAnchor'] for q in paths.values()),front[3],
                 calendar,clock['service'])
    one=flat.rx.costs(paths,front,False)
    for curve in (one,clock['wide'],jobs[231][2]):
        if len(curve)!=6 or curve!=sorted(curve) or min(curve)<=0:
            raise ValueError('Missing or non-monotone opening costs')
    pairs=[]
    peaks=[0]*3
    for i in range(count):
        t=row['firstByte']+i*v.FRAME
        for k in range(min(3,count-i)):
            flags=flat.flags(t,k,i,calendar,clock['service'])
            for cost,(start,stop,curve) in jobs.items():
                if start>t+flat.LIMITS[k]-v.READ or stop<t:
                    continue
                m=k+len(flags)+bool(cost)
                price=curve[m]
                if not k and cost!=231:
                    price=one[m]
                    if m==3:
                        price=split(t,row['nextT'],motion['lag'],second,paths,front)
                        if price<one[2]:
                            raise ValueError('Incomplete lower displacement counts')
                        pairs.append(dict(i=i,second=second-t,price=price))
                age=tx+v.READ+k*v.RX+cost+sum(p for _,p in flags)+price
                if age>flat.LIMITS[k]:
                    raise ValueError('Unproved read',i,k,cost,age)
                peaks[k]=max(peaks[k],age)
    return dict(byRun=peaks,pairs=pairs,anchor=gap,service=clock['service'])


def run(traces,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected FORKFGSPAN and FORKMOREMOVE with assertions enabled')
    fg,graph=later.rank.prior.load(PINS,inputs)
    assert fg['arbitraryExtra']==6 and fg['bedOff']==list(flat.fg.f.quiet.front.CURVES['bedOff'])
    assert (tx,v.FRAME,v.READ,v.RX,flat.rx.GAP)==(84,640,33,82,2470)
    assert [flat.tr.prev.rank(k) for k in range(3)]==flat.LIMITS==[1279,1919,1919]
    rows=fg['branches']['275']['cuts']
    row=rows['269']
    edges(rows['268'],row,rows['270'])
    result=check(row,graph['motion275']['269'],graph['paths'],fg['bedOff'])
    data=v.host.actual.load(traces/'pause-275.json',v.host.actual.PINS[275][0])
    measured=flat.tr.review(data,row['firstByte'],flat.size(269),result['byRun'],row['reads'])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,measured=measured,**result)


if __name__=='__main__':
    print('WAIT_RXFORK269',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
