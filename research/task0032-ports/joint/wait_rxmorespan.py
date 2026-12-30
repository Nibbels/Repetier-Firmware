"""X44 #2995. Joint read deadlines up to the last packet before B29325."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxsplitempty as empty, wait_rxrepeatspan as r

s,v,rx,prev,tail,h = r.s,r.v,r.rx,r.prev,r.tail,r.h
x,grid,fg = empty.x,r.grid,r.fg
PINS = {
    'REPEATSPAN':'91e7622e9f32aebe420fa244e97ef2da73a370e25314aaf520082ff209ca7395',
    'MORECUT':'30feb73c0b6f4f21148558a731208a1d96cfa8638d12355d8bdea1bfb14923cd',
    'SPLITEMPTY':'7de98ea47e5c0377bd0b121155b3de5bc90bb04a41959255729e150aafa299d0',
    **empty.PINS,
}


def right(point,plain,front,clock,first,last):
    """Begin with no pending RX, no old Timer1 and only plain steps left."""
    n=point['packet']
    count,k,end,t,b,o,due=empty.POINT[n]
    if (point['step']!=k or point['count']!=count or not first+end<point['at']<=first+end+5
            or point['nextT']!=first+t or point['nextB']!=first+b or point['nextO']!=first+o
            or point['nextA']!=(first+due if due else None)
            or not point['at']<first+count*v.FRAME<point['nextT']):
        raise ValueError('Different Timer1 or Timer0 boundary')
    cal=grid.calendar(point['at'],last+rx.p.TAIL)
    bs,os=cal
    if len(os)!=1 or os[0][1:]!=(first+o,80) or bs[0][1]!=first+b or b!=o+64:
        raise ValueError('Different ADC pair')
    wide=rx.costs([plain],front,True)
    single=rx.costs([plain],front,False)
    if not 0<plain['afterProbe']<128 or wide!=clock['wide'] or wide!=sorted(wide):
        raise ValueError('Different Timer1 bounds')
    interval=plain['anchor'][0]+x.PERIOD-4
    second=t+interval
    if interval!=2654 or first+t+(x.WINDOWS[n][1]-k-1)*interval<=last+rx.p.TAIL:
        raise ValueError('Possible subsequent segment')
    base=s.TX+v.READ
    fee=bs[0][2]
    pair=fee+80
    if max(c for _,_,c in bs)>fee or s.TX<v.RX:
        raise ValueError('Unpriced Timer0 or UART work')
    if n==102:
        # Only the stop is left. For ranks 2 and 3 allow it with both other vectors.
        by=[prev.pulse.price(i,wide,prev.pulse.OFF,fee,pair) for i in range(3)]
        no_stop=prev.pulse.price(0,wide,0,fee,pair)
        end_off=due+clock['service']['compa']+prev.pulse.OFF
        assert t<due<o and fee==495
        prices=[]
        for i in range(count,22):
            at=i*v.FRAME
            if at<due:
                # A fresh RX run has no earlier RX in the FIFO.
                select=s.TX+front[0]+6
                if at+select>=t:
                    raise ValueError('First read may meet Timer1 before OFF')
                prices.append(select+v.READ)
            elif at<=end_off:
                # If OFF contributes, waiting for OFF and then RX is continuous.
                if at+prev.hot.selection()>=second:
                    raise ValueError('A second Timer1 could interfere')
                with_stop=prev.pulse.price(0,single,prev.pulse.OFF,fee,pair)-(at-due)
                prices.append(max(no_stop,with_stop))
            else:
                prices.append(no_stop)
        by[0]=max(prices)
        detail=dict(endOff=end_off,prices=prices)
    else:
        # Without A, only the current UART or O can block B. O may also wait for B.
        assert n==106 and due is None and fee==558 and bs[1:]==[(29313,first+12958,379)]
        done_b=b+max(85,s.TX)+wide[0]+fee
        done_o=o+s.TX+wide[1]+fee+85
        latest=max(done_b,done_o)//v.FRAME*v.FRAME
        if latest+prev.hot.selection()>=second or done_b>=bs[1][1]-first:
            raise ValueError('Possible second Timer1 or another B at the ADC pair')
        by=[prev.pulse.price(i,wide,0,fee,pair) for i in range(3)]
        by[0]=max(prev.pulse.price(0,single,0,fee,pair),base+wide[1]+bs[1][2])
        detail=dict(doneB=done_b,doneO=done_o,latest=latest)
    if any(not 0<a<=prev.rank(i) for i,a in enumerate(by)):
        raise ValueError('Unproved second half',n,by)
    return dict(byRun=by,second=second,**detail)


def packet(row,graph,front,cal,points):
    n=row['packet']
    first=row['firstByte']
    last=prev.hot.last(first)
    stop=last+rx.p.TAIL
    assert fg.window(row['at'],stop)==0 and first==cal['first'][n-91]
    calendar=grid.calendar(row['at'],stop)
    paths,clock=h.motion(row,graph,front,calendar,x,limit=558)
    one,pair=rx.p.bounds(calendar,rx.p.horizon(clock['service'])[1])
    assert [one,pair[0],pair[-1]]==cal['windows'][n-91]
    proof=allowed=rest=None
    count=22
    if n in (99,100):
        proof,allowed=r.triple(n,paths,calendar,front,clock,row['at'],pair=(pair[0],pair[2]))
    if n in empty.POINT:
        point=points[n]
        count=point['count']
        rest=right(point,paths['plain'],front,clock,first,last)
    head=h.step.reads(first,calendar,clock,proof,allowed,count=count)
    by=head['byRun']
    if rest:
        by=list(map(max,zip(by,rest['byRun'])))
    return dict(packet=n,first=first,last=last,stopX=x.WINDOWS[n][1],
                pair=pair,earliest=clock['flags'][-1],service=clock['service'],
                booking=clock['booking'],byRun=by,head=head,rest=rest)


def next_start(traces,first):
    """Observation for the next window only. No duration or read claim for N107."""
    checks=[]
    for ms,(pin,_) in v.host.actual.PINS.items():
        data=v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times=[t-v.C for t,axis,sign,up,*_ in data['pulses'] if v.C<t and axis==0 and sign and up]
        timer,=([t-v.C for t in q] for q in data['rows']['17'] if q[1]<v.C+first<q[-1])
        edge=times[3201-1403]
        assert timer[1]<edge<first and times[3202-1403]>timer[-1]
        checks.append([*timer,edge,first,first-edge])
    assert checks==[[10052737,10052737,10057563,10053327,10053470,143]]*4
    return checks[0]


def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,state,mid,front,cal,graph=[s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert state['table']==graph['table']==x.TABLE
    assert mid['prior']==empty.PINS and front['through']==cal['through']==grid.END
    assert cal['first']==list(grid.TIMES) and front['arbitraryExtra']==6
    assert state['feature'][0]==pre['nextFeature']==front['posts'][-1][1]
    assert (s.TX,v.FRAME,v.RX,v.READ)==(84,640,82,33)
    assert [prev.rank(k) for k in range(3)]==[1279,1919,1919]
    prior=pre['observed']
    assert prior==[1826,9048830,9136425]
    rows=state['cuts']
    assert len(rows)==9 and graph['motion']==[x.bind(row) for row in rows]
    points={row['packet']:row for row in mid['points']}
    assert points.keys()==empty.POINT.keys()
    records=[]
    for n,row in enumerate(rows,98):
        record=packet(row,graph,front['narrow'],cal,points)
        count,end=h.review.check(n,prior,row,record)
        prior=[count,end,cal['first'][n+1-91] if n<106 else 10053470]
        records.append(record)
    assert [q['booking'] for q in records if q['booking']]==list(x.BASE)
    observed,checks=prev.replay(traces,98,records)
    assert prior==observed==[2024,9934012,10053470]
    assert observed[1]+rx.p.TAIL<grid.END+1==9982682<observed[-1]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks,nextB=grid.END+1,start107=next_start(traces,observed[-1]))


if __name__=='__main__':
    print('WAIT_RXMORESPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
