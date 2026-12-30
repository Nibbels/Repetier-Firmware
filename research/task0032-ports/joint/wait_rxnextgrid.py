"""X44 #2995. COMPB and overflow across the feature-only tick until B27370."""
from contextlib import redirect_stdout
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfirstgrid as first

v,t = first.v,first.t
q = t.q
BEGIN,END = 1160000,1975001
FIRST,LAST = 27172,27369
PIN = 'f429e823d5f613f9672c4bf4dec8ee6e6d465d2164177b999621a7e746ea41b5'
SPECIAL = {27175:336,27187:404,27200:495,27232:495,27250:407,27264:496,
           27265:379,27296:495,27312:335,27328:495,27360:498}


def calendar(begin=BEGIN,end=END):
    """Inclusive relative flag dates. No carry-in or Timer1 assumptions."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +1160000 through +1975001')
    b,o = [],[]
    for n in range(FIRST,LAST+1):
        f = v.BP+(n-v.B-1)*t.poll.GRID
        if begin<=f<=end:
            fee = SPECIAL.get(n,(339 if 2*n&4 else 270)+6*(n%39==0))
            b.append((n,f,fee))
    for n in range(7422,7472):
        f = first.s.wake.flag(n)
        if begin<=f<=end:
            o.append((n,f,80+5*((n-1)*3%125>=122)))
    return b,o


def cuts(n):
    if type(n) is not int or not t.FIRST<=n<=LAST:
        raise ValueError('Expected a COMPB number in the verified range')
    old = 2*(n-1)%256
    assert n%391 and t.pub.tick.EVERY==391
    skip = {0xdf24 if not old else 0xdf26,0xe148 if 2*n&4 else 0xe14a,
            0xe040 if not n%32 else 0xe042,0xe010 if n%39 else 0xe012,
            0xdffe if n%391==196 else 0xe000,0xe2da}
    if old==254:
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
    assert all(cuts(i)==t.cuts(i) for i in range(t.FIRST,t.LAST+1))
    b,o = calendar()
    for items,prior,period in zip((b,o),first.calendar(),(t.poll.GRID,t.poll.WRAP)):
        assert BEGIN<=items[0][1]<BEGIN+period and END-period<items[-1][1]<=END
        assert [x for x in prior if x[1]>=BEGIN]==[x for x in items if x[1]<=first.END]
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(items,items[1:]))
    assert [f-64 for n,f,_ in b if f%t.poll.WRAP==v.BP]==[f for _,f,_ in o]
    assert [n for n,f,fee in o if fee==85]==[7459]
    assert [n for n,f,_ in b if n%391 in (196,0)]==[27175]
    assert b[3]==(27175,first.END+1,336) and b[-1][1]+t.poll.GRID==END+1
    assert (LAST+1)%391==0 and v.C+END+t.B_MAX<127771904
    assert cuts(27265)==cuts(27009) and cuts(27264)==cuts(27072)|{0xdf6e,0xdf80}
    return b,o


def linked(root,archive):
    img = q.steady.Image(archive)
    assert img.name=='2995' and img.z is not None
    def visit(g,start,ins,cost,target):
        from pwm_sample_state import edge_cycles
        t.pub.flow(img.code,ins,cost)
        t.pub.anchors(ins)
        assert t.poll.paths(g,start,ins,cost,target)==(t.poll.NORMAL,t.poll.QUIET)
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
            price = longest(cuts(n))
            if n==27265:
                assert price==381
                price = max(longest(cuts(n)|{x,y}) for x in (0xdf4e,0xdf6a) for y in (0xdf5c,0xdf7c))
            assert fee==price,(n,f,fee,price)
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
        pubs = [(n,t,ch) for n,t,ch,_ in data['published'] if FIRST<=n<=LAST]
        assert [n for n,t,ch in pubs]==[n for n,f,fee in b if n%32==0]
        assert all(bs[n-1][2]<t<bs[n-1][-1] and ch==(n//32-1)%3 for n,t,ch in pubs)
        checks.append([bs[27174][-1]-bs[27174][1],max(bs[n-1][-1]-v.C-f for n,f,_ in b),
                       max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert checks==[[330,552,704]]*4
    return checks[0]


def run(root,archive,traces,prior):
    if not __debug__:
        raise ValueError('Enable assertions')
    record = first.s.load('FIRSTGRID',prior.read_bytes(),PIN)
    assert record['through']==first.END and record['start']<=BEGIN
    b,o = coverage()
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                special=[row for row in b if row[0] in SPECIAL],classes=linked(root,archive),
                observed=observed(traces),conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXNEXTGRID',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
