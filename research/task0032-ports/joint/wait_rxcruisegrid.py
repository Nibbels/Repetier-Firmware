"""X44 #2995. COMPB and overflow through the last flag before B27761."""
from contextlib import redirect_stdout
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnextgrid as prior

t,v,q = prior.t,prior.v,prior.q
BEGIN,END = 1966746,3576537
FIRST,LAST = 27368,27760
PIN = '102578ffe8939aa52451a97b71112d4cf6abbff55f7fc0683b0f62c6cde5aafd'


def price(n):
    """Compact table for these indices only. Check each total against a complete linked path."""
    if type(n) is not int or not FIRST<=n<=LAST:
        raise ValueError('Expected COMPB 27368..27760')
    fee = 339 if 2*n&4 else 270
    fee += 6*(n%39==0)+10*(n%391==0)-3*(n%391==196)
    fee += 68*(n%125==0)+65*(n%125==62)
    fee += 109*(n%128==1)
    if n%32==0:
        fee += 225+3*(n%96==0)-2*(n%128==0)
    return fee


def calendar(begin=BEGIN,end=END):
    """Inclusive relative flag dates, excluding any earlier services still in progress."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +1966746 through +3576537')
    b,o = [],[]
    for n in range(FIRST,LAST+1):
        f = v.BP+(n-v.B-1)*t.poll.GRID
        if begin<=f<=end:
            b.append((n,f,price(n)))
    for n in range(7471,7570):
        f = prior.first.s.wake.flag(n)
        if begin<=f<=end:
            o.append((n,f,80+5*((n-1)*3%125>=122)))
    return b,o


def pairs():
    """COMPB number, COMPB flag, preceding overflow number, combined own time."""
    b,o = calendar()
    by_flag = {f+64:(i,c) for i,f,c in o}
    rows = [(n,f,by_flag[f][0],fee+by_flag[f][1]) for n,f,fee in b if f in by_flag]
    assert len(rows)==len(o) and [r[0] for r in rows]==list(range(FIRST,LAST+1,4))
    return rows


def cuts(n):
    if type(n) is not int or not prior.FIRST<=n<=LAST:
        raise ValueError('Expected COMPB 27172..27760')
    pwm = 2*(n-1)%256
    assert t.pub.tick.EVERY==391
    skip = {0xdf24 if not pwm else 0xdf26,0xe148 if 2*n&4 else 0xe14a,
            0xe040 if not n%32 else 0xe042,0xe010 if n%39 else 0xe012,
            0xdffe if n%391==196 else 0xe000,0xe2da if n%391 else 0xe2d8}
    if pwm==254:
        skip |= {0xdf6e,0xdf80}
    if n%32==0:
        nxt = n//32%3
        assert t.pub.CHANNELS[nxt]&8
        skip |= {0xe10c if not nxt else 0xe10a,0xe122}
    if n%125 in (0,62):
        skip |= {0xdefa,0xdf0c if n%125 else 0xdf0e}
    else:
        skip.add(0xdefc)
    return frozenset(skip)


def coverage():
    assert all(cuts(i)==prior.cuts(i) for i in range(prior.FIRST,prior.LAST+1))
    b,o = calendar()
    for seq,old,period,delay in zip((b,o),prior.calendar(),(t.poll.GRID,t.poll.WRAP),
                                     (t.B_MAX,t.O_MAX),strict=True):
        assert [x for x in old if x[1]>=BEGIN]==[x for x in seq if x[1]<=prior.END]
        assert max(f for _,f,_ in old if f<BEGIN)+delay<BEGIN
        assert BEGIN<=seq[0][1]<BEGIN+period and END-period<seq[-1][1]<=END
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
    assert [n for n,f,fee in o if fee==85]==[7500,7542]
    assert [n for n,f,_ in b if n%391 in (196,0)]==[27370,27566]
    assert b[2]==(27370,prior.END+1,349) and b[-1][1]+t.poll.GRID==END+1
    assert (LAST+1)%391==0 and v.C+END+t.B_MAX<127771904
    assert max(fee for n,_,fee in b if n%32)==407
    assert all(cuts(n)==prior.cuts(27265) for n,_,_ in b if n%128==1)
    joint = pairs()
    assert max(x[-1] for x in joint if x[0]%32)==418
    assert max(x[-1] for x in joint if x[0]!=27456)==578
    assert [x for x in joint if x[-1]>578]==[(27456,2327258,7493,584)]
    return b,o


def linked(root,archive):
    img = q.steady.Image(archive)
    assert img.name=='2995' and img.z is not None
    def visit(g,start,ins,cost,target):
        from pwm_sample_state import edge_cycles
        t.pub.flow(img.code,ins,cost)
        t.pub.anchors(ins)
        assert len(g)==17013 and t.poll.paths(g,start,ins,cost,target)==(t.poll.NORMAL,t.poll.QUIET)
        tests = [0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc]
        quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,0xe150,*(p+4 for p in tests)}
        base = q.SYNC|q.STOP|quiet|{0xde68,0xe020}
        sites = {u[0] for u in g}
        edge = partial(edge_cycles,ins,cost,target)
        def finish(u):
            assert ins[u[0]][1]=='reti'
            return cost('reti')
        @cache
        def longest(skip):
            assert base|skip<=sites
            return t.comp.longest(g,start,edge,finish,base|skip)
        for n,f,fee in calendar()[0]:
            limit = longest(cuts(n))
            if n%128==1:
                assert limit==381
                limit = max(longest(cuts(n)|{x,y}) for x in (0xdf4e,0xdf6a) for y in (0xdf5c,0xdf7c))
            assert fee==limit,(n,f,fee,limit)
        return longest.cache_info().currsize
    with img.z, redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()),patch.object(q,'prices',visit):
        return q.linked(root,img)


def observed(traces):
    b,o = calendar()
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        bs,os = data['rows']['22'],data['rows']['23']
        for n,f,fee in b:
            flag,start,write,end = bs[n-1]
            assert flag-v.C==f and flag<=start<write<end<=start+fee
        for n,f,fee in o:
            flag,start,end = os[n-1]
            assert flag-v.C==f and flag<=start<end==start+fee
        pubs = [(n,at,ch) for n,at,ch,_ in data['published'] if FIRST<=n<=LAST]
        assert [n for n,at,ch in pubs]==[n for n,_,_ in b if n%32==0]
        assert all(bs[n-1][2]<at<bs[n-1][-1] and ch==(n//32-1)%3 for n,at,ch in pubs)
        checks.append([*(bs[n-1][-1]-bs[n-1][1] for n in (27370,27456,27566)),
                       max(bs[n-1][-1]-v.C-f for n,f,_ in b),max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert checks==[[343,494,330,674,676]]*4
    return checks[0]


def run(root,archive,traces,previous):
    if not __debug__:
        raise ValueError('Enable assertions')
    record = prior.first.s.load('NEXTGRID',previous.read_bytes(),PIN)
    assert record['through']==prior.END and record['start']<=BEGIN
    b,o = coverage()
    joint = pairs()
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],
                adc=[row for row in joint if row[0]%32==0],
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>prior.END) for seq in (b,o)],
                classes=linked(root,archive),observed=observed(traces),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXCRUISEGRID',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
