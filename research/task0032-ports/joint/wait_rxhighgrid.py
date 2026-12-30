"""X44 #2995. COMPB and overflow across B28934 through the last clock before B29325."""
from functools import cache
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlategrid as old, wait_rxpostgrid as post

base,t,v,lease = old.base,old.t,old.v,old.lease
BEGIN,END = 8372890,old.END+391*t.poll.GRID
FIRST,LAST = 28932,29324
TIMES = (8438956,8547393,8639758,8743833,8836638,8943233,9035390,9136425,
         9237352,9336521,9429205,9531212,9627509,9729821,9824370,9920572)
PINS = {
    'LATEGRID':'9c5162a3756bcded2e51dbeabf2ddf43309f8914e1a7ee22eb078b4f2850435b',
    'LATELEASE':old.PINS['LATELEASE'],
}


@cache
def table():
    with patch.object(base,'LAST',LAST):
        b = tuple((n,v.BP+(n-v.B-1)*t.poll.GRID,base.price(n)) for n in range(FIRST,LAST+1))
    o = tuple((n,post.prior.base.wake.flag(n),80+5*((n-1)*3%125>=122)) for n in range(7862,7961))
    return b,o


def calendar(begin=BEGIN,end=END):
    """Inclusive flag dates. Account separately for services pending at begin."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +8372890 through +9982681')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def pairs():
    b,o = calendar()
    before = {f+64:(i,c) for i,f,c in o}
    rows = [(n,f,before[f][0],fee+before[f][1]) for n,f,fee in b if f in before]
    assert len(rows)==len(o) and [r[0] for r in rows]==list(range(FIRST,LAST+1,4))
    return rows


def extend(cut,sync,until):
    """Use the original N38 cut, without needing a later renewal at B28934."""
    if (type(until) is not int or cut['at']!=lease.AT or cut['through']!=old.END+t.B_MAX
            or until<cut['through'] or cut['memory']!=lease.PIN):
        raise ValueError('Different Timer3 or Timer5 cut')
    expanded = {}
    for key,start in zip(('timer3','timer5'),lease.prior.START,strict=True):
        word = cut[key]['target']
        if lease.deadline(start,cut['at'],cut['through'],word)!=cut[key]:
            raise ValueError('Different guard at B28933')
        expanded[key] = lease.deadline(start,cut['at'],until,word)
    wrap = expanded['timer3']['wrap']
    flag = old.table()[0][old.SYNC-old.FIRST][1]
    if sync!=[wrap,old.SYNC,flag+t.B_MAX] or not sync[-1]<BEGIN<until<wrap+t.poll.T3:
        raise ValueError('Missing TOV3 clearance or a new Timer3 wrap')
    return dict(at=cut['at'],through=until,last=cut['last'],memory=cut['memory'],**expanded)


def coverage():
    b,o = calendar()
    for seq,previous,period,delay in zip((b,o),old.calendar(),(t.poll.GRID,t.poll.WRAP),
                                         (t.B_MAX,t.O_MAX),strict=True):
        assert [x for x in previous if x[1]>=BEGIN]==[x for x in seq if x[1]<=old.END]
        assert max(f for _,f,_ in previous if f<BEGIN)+delay<BEGIN
        assert BEGIN<=seq[0][1]<BEGIN+period and END-period<seq[-1][1]<=END
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
    assert [r for r in b if r[0]%391 in (0,196)]==[(28934,old.END+1,349),(29130,9183962,336)]
    assert b[-1][1]+t.poll.GRID==END+1 and (LAST+1)%391==0
    assert max(c for n,_,c in b if n%32)==413 and max(c for _,_,c in b)==558
    assert [r for r in pairs() if r[-1]>578]==[(29152,9274074,7917,580),(29312,9929434,7957,638)]
    return b,o


def prefix(g,start,ins,cost):
    """Fixed COMPB work. Ignore entry, vector jump, and everything after the prologue."""
    u = start
    counts = {'push':0,'in':0,'eor':0}
    for pc in range(0xde92,0xded8,2):
        op = ins[pc][1]
        if u[0]!=pc or op not in counts or len(g[u])!=1 or cost(op)!=(2 if op=='push' else 1):
            raise ValueError('Different COMPB prologue')
        counts[op] += 1
        u, = g[u]
    if u[0]!=0xded8 or counts!={'push':30,'in':4,'eor':1}:
        raise ValueError('Incomplete COMPB prologue')
    return sum(count*cost(op) for op,count in counts.items())


def linked(root,archive):
    # TOV3 was cleared by B28672. The no-wrap graph now applies again.
    paths = t.poll.paths
    measured = []
    def check(g,start,ins,cost,target):
        measured.append(prefix(g,start,ins,cost))
        return paths(g,start,ins,cost,target)
    with patch.object(base,'LAST',LAST),patch.object(base,'calendar',calendar),patch.object(t.poll,'paths',check):
        classes = base.linked(root,archive)
    minimum, = measured
    assert minimum==65
    return classes,minimum


def windows():
    with patch.object(post,'calendar',calendar),patch.object(post,'pairs',pairs),patch.object(post,'TIMES',TIMES):
        return post.windows()


def observed(traces,minimum):
    b,o = calendar()
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        bs,os = data['rows']['22'],data['rows']['23']
        for n,f,fee in b:
            flag,start,write,end = bs[n-1]
            assert flag-v.C==f and flag<=start<write<end and minimum<=end-start<=fee
        for n,f,fee in o:
            flag,start,end = os[n-1]
            assert flag-v.C==f and flag<=start<end==start+fee
        pubs = [(n,at,ch) for n,at,ch,_ in data['published'] if FIRST<=n<=LAST]
        assert [n for n,at,ch in pubs]==[n for n,_,_ in b if n%32==0]
        assert all(bs[n-1][2]<at<bs[n-1][-1] and ch==(n//32-1)%3 for n,at,ch in pubs)
        for k,first in enumerate(TIMES,91):
            off = 68+22*(k-15)
            assert [r[0]-v.C for r in data['received'][off:off+22]]==[first+v.FRAME*i for i in range(22)]
        checks.append([*(bs[n-1][-1]-bs[n-1][1] for n in (28934,29000,29024,29130,29250,29312,29313)),
                       max(bs[n-1][-1]-v.C-f for n,f,_ in b),max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert checks==[[343,331,485,330,406,550,364,720,774]]*4
    return checks[0]


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==old.END and record['start']<BEGIN
    assert record['first']==list(old.TIMES) and old.TIMES[-1]+21*v.FRAME+post.span.TAIL<BEGIN
    updated = extend(leases['cuts'][-1],record['sync'],END+t.B_MAX)
    b,o = coverage()
    joint = pairs()
    feature = b[29130-FIRST][1]
    assert TIMES[7]+21*v.FRAME+post.span.TAIL<feature<feature+t.B_MAX<TIMES[8]
    assert TIMES[-1]+21*v.FRAME+post.span.TAIL<END
    classes,minimum = linked(root,archive)
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],guard=updated,
                adc=[row for row in joint if row[0]%32==0],first=TIMES,windows=windows(),
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>old.END) for seq in (b,o)],
                classes=classes,minimumB=minimum,observed=observed(traces,minimum),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXHIGHGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
