"""X44 #2995. Joint Timer1, Timer0 and UDR0 deadlines in N77..80."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlatefg as fg, wait_rxlategrid as grid, wait_rxnextx as x
from joint import wait_rxleveltail as tail, wait_rxpostspan as prior

s,v,rx,timer,pulse=prior.s,prior.v,prior.rx,x.fast.timer,prior.pulse
PINS={
    'NEXTCUT':x.PINS['NEXTCUT'],
    'NEXTX':'6b7295a35791ac2f0dca10c4b9163c352f81e55b5bf3c0b9fdcb7e826c96d26a',
    'LATEFG':'db97a24d56028da583db9e926e974be92bedcc212dcfc35918a7032d6bd7bc79',
    'LATEGRID':'9c5162a3756bcded2e51dbeabf2ddf43309f8914e1a7ee22eb078b4f2850435b',
    'BRAKETX':tail.PINS['BRAKETX'],
}
OWNERS=('keepOld','keepNew')


def motion(paths,row,front,calendar):
    b,o=calendar
    if (row['irq'] or not row['enabled'] or row['skip'] or row['fifo'] or row['pending']
            or row['mask']!=0x205 or row['lead']!=20 or not row['neutral']
            or row['compa'][-1][-1]+rx.GAP>=row['nextT']
            or (b[0][1],o[0][1])!=(row['nextB'],row['nextO'])):
        raise ValueError('Unverified cut or COMPA carry')
    heavy=max(t for _,_,t in b)
    if heavy>339 or max(t for _,_,t in o)>85:
        raise ValueError('Timer0 work outside these four windows')
    wide=rx.costs(paths,front,True)
    service=tail.tail.n.response(wide,heavy,85,rx.GAP)
    if max(service['compb'],service['overflow'])+rx.p.TAIL-v.READ>=4032:
        raise ValueError('Another Timer0 pair might interfere')
    lag=heavy+front[0]+6
    wall=timer.service.service(max(q['full'] for q in paths.values()),14700,True)
    flags=[row['nextT']]
    bookings=[]
    for k in range(row['step']+1,row['step']+1+x.COUNT):
        kinds={x.name(k,d) for d in (0,2)}
        if k in x.BASE:
            assert kinds==set(OWNERS)
            bookings.append((k,flags[-1]+min(paths[q]['read'][0] for q in kinds)))
        flags.append(flags[-1]+min(timer.interval(paths[q],x.PERIOD,lag,wall)[0] for q in kinds))
    (booking,at),=bookings
    assert x.following(paths,row)['earliest']==flags[-1]
    owners={q:paths[q] for q in OWNERS}
    return dict(flags=flags,service=service,wide=wide,booking=booking,pulse=at,off=at+rx.GAP,
                lag=lag,wall=wall,inside=pulse.inside(owners))


def refine(paths,calendar,front,clock):
    """The first N77 read may meet a pending stop together with B28568/O7771."""
    b,o=calendar
    pair,=o
    if (len(b)<2 or b[:2]!=[(28567,6877914,339),(28568,6882010,270)]
            or pair!=(7771,6881946,80) or pair[1]+64!=b[1][1]):
        raise ValueError('Different Timer0 pair or previous B')
    fees=b[1][2],pair[2]
    proof=tail.bound(paths,OWNERS,front,b[0][2],fees,max(c for _,_,c in b),85)
    if proof['service']!=clock['service'] or proof['wide']!=clock['wide']:
        raise ValueError('Different returning path assumptions')
    return proof


def carried(t,until,calendar,extra,clock):
    """First read with OFF and the paired B/O. Start at the earlier B flag
    if B is still pending or active at t. Otherwise omit B altogether."""
    b,o=calendar
    (i,compb),(j,overflow)=extra
    f, = (at for n,at,fee in b if (n,fee)==(i,compb))
    if (not f<=t or until!=t+prior.hot.selection() or until-f>=rx.GAP
            or (j,f-64,overflow) not in o or f+clock['service']['compb']<t
            or prior.eligibility(b,f,until,clock['service']['compb'])!=[(i,compb)]
            or prior.eligibility(o,f,until,clock['service']['overflow'])!=[(j,overflow)]):
        raise ValueError('Unverified continuous wait from B')
    wide=clock['wide']
    if (len(wide)!=6 or min(wide)<=0 or wide!=sorted(wide)
            or not v.RX<=s.TX<pulse.PULSE or max(overflow,pulse.OFF)>pulse.PULSE):
        raise ValueError('Invalid selection curve or ISR remainder')
    absent=s.TX+wide[2]+overflow+pulse.OFF+v.READ
    # From f until t, a B that affects RX excludes new UART selections.
    # An A already active at f may be the pulse. At most one A can
    # start from f through the deadline, necessarily OFF in this class.
    active=pulse.PULSE+wide[3]+compb+overflow+pulse.OFF+v.READ-(t-f)
    return max(absent,active)


def reads(first,calendar,clock,proof,allowed=((28568,270),(7771,80)),*,carry=False,count=22):
    """The caller proves the exact pair and the predecessor costs for its own window."""
    if type(count) is not int or not 1<=count<=22:
        raise ValueError('Expected one packet or a prefix ending with an empty FIFO')
    if rx.p.TAIL-v.READ+pulse.PULSE>=rx.GAP:
        raise ValueError('Possible second A')
    b,o=calendar
    service=clock['service']
    critical=[]
    by={a:[0]*3 for a in (0,pulse.PULSE,pulse.OFF)}
    for i in range(count):
        t=first+i*v.FRAME
        for k in range(min(3,count-i)):
            until=t+prior.rank(k)-v.READ
            extra=(prior.eligibility(b,t,until,service['compb'])+
                   prior.eligibility(o,t,until,service['overflow']))
            choices=[(0,clock['wide'])]
            if clock['pulse']<=until:
                choices.append((pulse.PULSE,clock['inside']))
            if clock['off']<=until:
                if k==0 and len(extra)==2:
                    if tuple(extra)!=allowed or (proof is None)!=carry:
                        raise ValueError('Missing proof for simultaneous stop, B and O')
                    critical.append(i)
                    if carry:
                        wait=carried(t,until,calendar,extra,clock)
                        if wait>prior.rank(k):
                            raise ValueError('Unproved carried OFF',i,wait)
                        by[pulse.OFF][k]=max(by[pulse.OFF][k],wait)
                    else:
                        choices.append((pulse.OFF,proof['prices']))
                else:
                    choices.append((pulse.OFF,clock['wide']))
            for a,curve in choices:
                if len(curve)!=6 or list(curve)!=sorted(curve) or min(curve)<=0:
                    raise ValueError('Missing monotone opening costs')
                own=curve[k+len(extra)+int(bool(a))]
                wait=s.TX+v.READ+k*v.RX+a+sum(fee for _,fee in extra)+own
                if wait>prior.rank(k):
                    raise ValueError('Unproved read',i,k,a,wait)
                by[a][k]=max(by[a][k],wait)
    return dict(byRun=list(map(max,zip(*by.values()))),classes=by,critical=critical)


def packet(paths,row,front):
    first=row['firstByte']
    last=prior.hot.last(first)
    stop=last+rx.p.TAIL
    assert fg.window(row['at'],stop)==0 and row['at']<first
    calendar=grid.calendar(row['at'],stop)
    names={x.name(k,d) for k in range(row['step']+1,row['step']+1+x.COUNT) for d in (0,2)}
    local={q:paths[q] for q in names}
    clock=motion(local,row,front,calendar)
    assert clock['flags'][-1]>stop
    proof=refine(local,calendar,front,clock) if row['packet']==77 else None
    if proof:
        window=proof['geometry']
        assert calendar[0][1][1]-window['bLatest']-window['last']>row['at']
    result=reads(first,calendar,clock,proof)
    return dict(packet=row['packet'],first=first,last=last,firstX=row['step']+1,
                proof=proof,**clock,**result)


def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    state,graph,front,cal,tx=[s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert front['prior']['NEXTCUT']==PINS['NEXTCUT'] and front['through']==cal['through']==grid.END
    assert front['arbitraryExtra']==6 and front['intervals'][0]==list(fg.INTERVALS[0])
    assert cal['first']==list(grid.TIMES) and cal['windows'][:4]==grid.windows()[:4]
    assert tx['frame']==v.FRAME==640 and tx['graph']['prices']==[tail.tx.EMPTY,74,78,tail.tx.FULL]
    assert tx['ring']['withoutWrite']==127 and (tail.tx.EMPTY,tail.tx.FULL,s.TX)==(61,84,84)
    assert (v.RX,v.READ,prior.hot.selection())==(82,33,1246)
    assert [prior.rank(k) for k in range(3)]==[1279,1919,1919]
    rows=state['cuts'][:4]
    assert graph['motion']==x.trajectory(rows) and min(graph['gates'].values())>198
    paths=graph['paths']
    assert all(paths[q]['beforeRound']==graph['gates'][q] for q in OWNERS)
    records=[]
    for i,row in enumerate(rows):
        assert row['firstByte']==cal['first'][i] and row['packet']==77+i
        if records:
            assert records[-1]['last']+rx.p.TAIL<row['at']
        records.append(packet(paths,row,front['narrow']))
    assert [q['booking'] for q in records]==list(x.BASE)
    assert [q['critical'] for q in records]==[[3,4,5,6],[],[],[]]
    observed,checks=prior.replay(traces,77,records)
    assert observed==[1452,records[-1]['last'],grid.TIMES[4]]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks,through=records[-1]['last']+rx.p.TAIL)


if __name__=='__main__':
    print('WAIT_RXNEXTJOINT',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
