"""X44 #2995. COMPB and overflow across the Timer3 wrap before B28934."""
from contextlib import redirect_stdout
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostgrid as old, wait_rxlatelease as lease

v,t,base = old.v,old.t,old.prior.prior
q = base.q
BEGIN,END = 6767258,lease.END
FIRST,LAST,SYNC = 28540,28933,28672
TIMES = (6879041,6988163,7096346,7204107,7387396,7498678,7590790,
         7725448,7820328,7925529,8017137,8118905,8216666,8314090)
PINS = {
    'POSTGRID':'f7a6932e0deacc41832f39aada24e258a51877511be82e01dcc7089a0602f98e',
    'LATELEASE':'d11fbaf73961d69ae4c78d0e3c8601b6c894491696b0d107d2feeae089fdd5e2',
}


@cache
def table():
    with patch.object(base,'LAST',LAST):
        b = tuple((n,v.BP+(n-v.B-1)*t.poll.GRID,base.price(n)+140*(n==SYNC))
                  for n in range(FIRST,LAST+1))
    o = tuple((n,old.prior.base.wake.flag(n),80+5*((n-1)*3%125>=122)) for n in range(7764,7863))
    return b,o


def calendar(begin=BEGIN,end=END):
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +6767258 through +8381145')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def pairs():
    b,o = calendar()
    before = {f+64:(i,c) for i,f,c in o}
    rows = [(n,f,before[f][0],fee+before[f][1]) for n,f,fee in b if f in before]
    assert len(rows)==len(o) and [r[0] for r in rows]==list(range(FIRST,LAST+1,4))
    return rows


def coverage(wrap):
    b,o = calendar()
    for seq,previous,period,delay in zip((b,o),old.calendar(),(t.poll.GRID,t.poll.WRAP),
                                         (t.B_MAX,t.O_MAX),strict=True):
        assert [x for x in previous if x[1]>=BEGIN]==[x for x in seq if x[1]<=old.END]
        assert max(f for _,f,_ in previous if f<BEGIN)+delay<BEGIN
        assert BEGIN<=seq[0][1]<BEGIN+period and END-period<seq[-1][1]<=END
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
    assert [r for r in b if r[0]%391 in (0,196)]==[(28543,old.END+1,349),(28739,7582426,336)]
    assert b[-1][1]+t.poll.GRID==END+1 and (LAST+1)%391==0
    f = b[SYNC-FIRST][1]
    if not (b[SYNC-32-FIRST][1]+t.B_MAX<wrap<f and END+t.B_MAX<wrap+t.poll.T3):
        raise ValueError('Timer3 can wrap during another ADC publication')
    assert max(c for n,_,c in b if n!=SYNC)==504
    assert max(c for _,_,c in b)==633 and max(r[-1] for r in pairs())==713
    return b,o


def witness(g,start,ins):
    op = partial(q.steady.op,ins)
    assert op(0xde54)==op(0xde66)==('sbic','0x18, 0')
    assert op(0xde56)==('call','0xd13e') and op(0xde68)==('rjmp','.+8')
    assert op(0xd1f8)==('ldi','r24, 0x01') and op(0xd1fa)==('out','0x18, r24')
    # Non-publications cannot enter the clock snapshot. On publication the
    # first TOV3 observation either skips the call or acknowledges the flag.
    marks = {0xde54,0xde56,0xd1fa,0xde66,0xde68,0xe102}
    pending,ends = {start:{()}},set()
    for u in nx.topological_sort(g):
        rows = pending.pop(u,set())
        if u[0] in marks:
            rows = {r+(u[0],) for r in rows}
        if not g[u]:
            ends.update(rows)
        for z in g[u]:
            pending.setdefault(z,set()).update(rows)
    assert all(not row or row[-1]==0xe102 for row in ends)
    assert all(row[:row.index(0xde68)] in ((0xde54,0xde66),(0xde54,0xde56,0xd1fa,0xde66))
               for row in ends if 0xde68 in row)
    assert {row for row in ends if 0xde68 not in row}=={(),(0xde54,0xde66,0xe102),(0xde54,0xde56,0xd1fa,0xde66,0xe102)}


def linked(root,archive):
    img = q.steady.Image(archive)
    assert img.name=='2995' and img.z is not None
    def visit(g,start,ins,cost,target):
        from pwm_sample_state import edge_cycles
        t.pub.flow(img.code,ins,cost)
        t.pub.anchors(ins)
        assert len(g)==17013 and t.poll.paths(g,start,ins,cost,target)==(t.poll.NORMAL,t.poll.QUIET)
        witness(g,start,ins)
        edge = partial(edge_cycles,ins,cost,target)
        tests = [0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc]
        quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,0xe150,*(p+4 for p in tests)}
        common = q.STOP|quiet|{0xde68,0xe020}
        sites = {u[0] for u in g}
        def finish(u):
            assert ins[u[0]][1]=='reti'
            return cost('reti')
        @cache
        def longest(skip):
            assert common|skip<=sites
            return t.comp.longest(g,start,edge,finish,common|skip)
        for n,f,fee in calendar()[0]:
            skip = base.cuts(n)|q.SYNC
            limit = longest(skip)
            if n==SYNC:
                assert limit==493
                limit = longest(skip-{0xde56})
            if n%128==1:
                assert limit==381
                limit = max(longest(skip|{x,y}) for x in (0xdf4e,0xdf6a) for y in (0xdf5c,0xdf7c))
            assert fee==limit,(n,f,fee,limit)
        return longest.cache_info().currsize
    with img.z, redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()), \
         patch.object(base,'LAST',LAST),patch.object(q,'prices',visit):
        return q.linked(root,img)


def windows():
    with patch.object(old,'calendar',calendar),patch.object(old,'pairs',pairs),patch.object(old,'TIMES',TIMES):
        return old.windows()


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
        for k,first in enumerate(TIMES,77):
            off = 68+22*(k-15)
            assert [r[0]-v.C for r in data['received'][off:off+22]]==[first+v.FRAME*i for i in range(22)]
        checks.append([*(bs[n-1][-1]-bs[n-1][1] for n in (28543,SYNC,28739)),
                       max(bs[n-1][-1]-v.C-f for n,f,_ in b),max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert len(checks)==4 and all(row==checks[0] for row in checks)
    return checks[0]


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [old.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==old.END and record['start']<BEGIN
    pre,new = leases['cuts']
    assert pre['at']<BEGIN<old.END<pre['through']==new['at']<TIMES[0]
    assert new['through']>=END+t.B_MAX and leases['prior']==old.PINS['POSTLEASE']
    wrap = new['timer3']['wrap']
    b,o = coverage(wrap)
    joint = pairs()
    stop = b[SYNC-FIRST][1]+t.B_MAX
    assert TIMES[3]+21*v.FRAME+old.span.TAIL<wrap<stop<TIMES[4]
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],sync=[wrap,SYNC,stop],
                adc=[row for row in joint if row[0]%32==0],first=TIMES,windows=windows(),
                ordinary=[max(c for n,f,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>old.END) for seq in (b,o)],
                classes=linked(root,archive),observed=observed(traces),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXLATEGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
