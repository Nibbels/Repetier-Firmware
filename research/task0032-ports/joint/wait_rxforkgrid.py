"""X44 #2995. Conditional Timer0 grid for all four input schedules after N237."""
from functools import cache
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlastgrid as old, wait_rxlategrid as late

base,t,v,lease,post,core = old.base,old.t,old.v,old.lease,old.post,old.core
BEGIN,END = 23134874,33040164
FIRST,LAST,SYNC = 32536,34954,32768
PINS = {
    'LASTGRID':'b5c155b53d54c863c0613d61a56c897a6713356626ad201e015dbbeff758a7fb',
    'LASTFG':'581376c0daa320836853ec1865bf8224afead9cce2d8fd8ce0a143ffc03a9644',
}
ENDS = {0:26926239,200:28998005,275:29544195,500:33040164}
BURST = {0:238,200:243,275:243,500:244}


@cache
def table():
    b,o = core.dates(FIRST,LAST,8763,9367)
    return tuple((n,f,c+140*(n==SYNC)) for n,f,c in b),o


def calendar(begin=BEGIN,end=END):
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Outside the split Timer0 calendar')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def pairs():
    return core.join(*calendar())


def coverage(wrap):
    b,o = calendar()
    for seq,prev,period,delay in zip((b,o),old.calendar(),(t.poll.GRID,t.poll.WRAP),
                                     (t.B_MAX,t.O_MAX),strict=True):
        assert [r for r in prev if r[1]>=BEGIN]==[r for r in seq if r[1]<=old.END]
        assert max(f for _,f,_ in prev if f<BEGIN)+delay<BEGIN
        assert BEGIN<=seq[0][1]<BEGIN+period and seq[-1][1]<=END<seq[-1][1]+period
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
    if not b[SYNC-32-FIRST][1]+t.B_MAX<wrap<b[SYNC-FIRST][1]<END<wrap+t.poll.T3-t.B_MAX:
        raise ValueError('Different Timer3 epoch or ADC crossing')
    assert b[SYNC-FIRST]==(32768,24085210,633)
    assert len(pairs())==len(o) and max(r[-1] for r in pairs())==713
    return b,o


def linked(root,archive):
    # The earlier wrap checker prices the extra TOV3 path and all PWM starts.
    assert late.base is base and all(n%39 and n%125 not in (0,62) and n%391 not in (0,196)
                                     for n,_,_ in calendar()[0] if n%128==1)
    with patch.object(late,'LAST',LAST),patch.object(late,'SYNC',SYNC),patch.object(late,'calendar',calendar):
        return late.linked(root,archive)


def windows(trace,ms,start):
    """Combine contiguous host traffic. Never presume FIFO reset between adjacent packets."""
    offset = 68+(238-15)*22
    packets = trace['packets'][238-15:]
    received = trace['received']
    assert len(packets)==36 and len(received)==5734
    spans = []
    for k,(n,a,b) in enumerate(packets,238):
        size = 22 if k<=270 else 10 if k<=272 else 14
        assert n==k and b-a==size*v.FRAME and a>=v.C+start
        assert [x for x,_ in received[offset:offset+size]]==list(range(a+v.FRAME,b+1,v.FRAME))
        offset += size
        first = a-v.C+v.FRAME
        if spans and spans[-1][3]==a-v.C:
            spans[-1][1] = k
            spans[-1][3] = b-v.C
        else:
            assert not spans or spans[-1][3]+post.span.TAIL<a-v.C
            spans.append([k,k,first,b-v.C])
    assert offset==len(received) and spans[-1][-1]+post.span.TAIL==ENDS[ms]
    assert spans[0][1:3]==[BURST[ms],start+v.FRAME]
    assert all(a==b for a,b,_,_ in spans[1:])
    carry,width = post.span.horizon(dict(compb=1917,overflow=2109))
    assert width==3995
    prices = []
    for n,z,first,last in spans:
        b,o = calendar(first-carry,last+1246)
        pair = [(i,j,c+d) for i,f,c in b for j,g,d in o if abs(g-f)<=width]
        assert b and all(f-g==64 for _,f,_ in b for _,g,_ in o if abs(g-f)<=width)
        one = max(c for _,_,c in b+o)
        peak = max(pair,key=lambda r:r[-1],default=None)
        assert not any(i==SYNC for i,_,_ in b)
        prices.append([n,z,first,last,one,peak])
    return prices


def remaining(origin,q,n,stop):
    target = lease.lift((q-origin)//lease.prior.DIV,n)
    margin = origin+(target-4)*lease.prior.DIV-stop
    if margin<=0 or stop<=q:
        raise ValueError('Uncovered guard before next renewal',q,stop)
    return margin


def guards(trace,t5,at,until,expected):
    """Reuse the mask and compare proof for the observed renewal schedules only."""
    p = lease.prior
    base = p.origin(p.START[0])
    grants = [(q,lease.lift((q-base)//p.DIV,n)) for q,n in trace['grants'] if q<v.C+until]
    data = trace|dict(grants=grants)
    target = lease.lift((v.C+at-base)//p.DIV,expected[0])
    initial = p.prefix(data,t5,at,[target,expected[1]])
    assert initial==[22835574,22845473]
    writes = [r for r in t5[3] if r[0]<v.C+until]
    last = p.prefix(data,t5,until,[grants[-1][1],writes[-1][2]])
    # Bound every interval between the previous and next writes or the horizon.
    result = []
    for start,rows in zip(p.START,(grants,[(q,n) for q,_,n,_ in writes]),strict=True):
        origin = p.origin(start)-v.C
        times = [(q-v.C,n%lease.MOD) for q,n in rows]
        later = [r for r in times if r[0]>=at]
        before = max(r for r in times if r[0]<at)
        assert before[0]==initial[len(result)] and before[1]==expected[len(result)]
        result.append([])
        for (q,n),stop in zip([before,*later],[r[0] for r in later]+[until],strict=True):
            result[-1].append((q,n,stop,remaining(origin,q,n,stop)))
    assert [r[-1][0] for r in result]==last
    return result


def observe(trace,end,minimum):
    b,o = calendar(BEGIN,end)
    bs,os = trace['rows']['22'],trace['rows']['23']
    for n,f,fee in b:
        flag,start,write,ret = bs[n-1]
        assert flag-v.C==f and flag<=start<write<ret and minimum<=ret-start<=fee
    for n,f,fee in o:
        flag,start,ret = os[n-1]
        assert flag-v.C==f and flag<=start<ret==start+fee
    pubs = [(n,at,ch) for n,at,ch,_ in trace['published'] if FIRST<=n<=b[-1][0]]
    assert [n for n,at,ch in pubs]==[n for n,_,_ in b if n%32==0]
    assert all(bs[n-1][2]<at<bs[n-1][-1] and ch==(n//32-1)%3 for n,at,ch in pubs)
    _,entry,_,ret = bs[SYNC-1]
    return [b[-1][0],o[-1][0],ret-entry,max(bs[n-1][-1]-v.C-f for n,f,_ in b),
            max(os[n-1][-1]-v.C-f for n,f,_ in o)]


def run(root,archive,traces,progress,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==leases['through']==old.END
    at = leases['intervals'][0][0]
    cuts = old.extend(record['guard'],leases['guards'],at,old.END+t.B_MAX,BEGIN,old.END)
    assert at==22859835 and cuts['timer3']['nextWrap']==24074778
    b,o = coverage(cuts['timer3']['nextWrap'])
    assert [*o[0]]==record['tail'] and o[0][1]+t.O_MAX==record['overflowDeadline']
    result = {}
    starts = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        trace = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        t5 = v.host.actual.load(progress/f't5-{ms}.json',lease.prior.lease.PINS[ms])
        _,start = old.prefix(trace)
        assert start==old.END+1+ms*16000
        starts.append(start)
        targets = [cuts[k]['target'] for k in ('timer3','timer5')]
        end = ENDS[ms]
        costs = windows(trace,ms,start)
        fees = [sum(c for n,f,c in seq if f>old.END) for seq in calendar(BEGIN,end)]
        result[ms] = dict(through=end,windows=costs,afterPrior=fees,
                          guards=guards(trace,t5,at,end+t.O_MAX,targets),
                          observed=observe(trace,end,record['minimumB']))
    assert sorted(starts)==record['starts238'] and max(ENDS.values())==END
    assert max(r[4] for rows in result.values() for r in rows['windows'])==498
    assert max(r[5][-1] for rows in result.values() for r in rows['windows'] if r[5])==578
    classes = linked(root,archive)
    return dict(build=2995,start=BEGIN,through=END,classes=classes,wrap=cuts['timer3']['nextWrap'],
                ticks=[r for r in b if r[0]%391 in (0,196)],adc=[r for r in pairs() if r[0]%32==0],
                branches=result,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXFORKGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
