"""X44 #2995. COMPB and overflow across B29325 up to the clock before B29716."""
from functools import cache
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhighgrid as old, wait_rxhighfg as fg

base,t,v,lease,post = old.base,old.t,old.v,old.lease,old.post
BEGIN,END = 9978522,old.END+391*t.poll.GRID
FIRST,LAST = 29324,29715
TIMES = (10053470,10192125,10287633,10375488,10492250,10586514,10678416,10769698,
         10862428,10944265,11037124,11121465,11234208,11327543,11412623,11499020)
PINS = {
    'HIGHGRID':'97abc16fb4f7a7891aa4c7fda76673688b1ee23abdc7eadc776d7808e7782b23',
    'HIGHFG':'055af3dbc2866bb479776d949b9bfca7b42b2a4e1daba175c6a1ad1c831fc735',
}


@cache
def dates(first,last,lo,hi):
    with patch.object(base,'LAST',last):
        b = tuple((n,v.BP+(n-v.B-1)*t.poll.GRID,base.price(n)) for n in range(first,last+1))
    o = tuple((n,post.prior.base.wake.flag(n),80+5*((n-1)*3%125>=122)) for n in range(lo,hi+1))
    return b,o


def table():
    return dates(FIRST,LAST,7960,8058)


def calendar(begin=BEGIN,end=END):
    """Inclusive flag dates. Account separately for services pending at begin."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +9978522 through +11584217')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def join(b,o):
    before = {f+64:(i,c) for i,f,c in o}
    rows = [(n,f,before[f][0],fee+before[f][1]) for n,f,fee in b if f in before]
    assert [r[0] for r in rows]==list(range(b[0][0],b[-1][0]+1,4))
    return rows


def pairs():
    b,o = calendar()
    rows = join(b,o)
    # O8058 belongs to this date range. Its B partner starts the next one.
    assert len(rows)==len(o)-1 and o[-1]==(8058,END+1-64,80)
    return rows


def checked(base,at,until,word):
    a,b = [(x-base)//lease.prior.DIV for x in (at,until)]
    guard = base+(word-4)*lease.prior.DIV
    if not (0<a<b<word<lease.MOD and 5<=word-b<=word-a<=12500 and
            word<=a+12500<=b+12500<lease.MOD and guard>until):
        raise ValueError('Uncovered Timer3 or Timer5 deadline')
    return dict(target=word,guard=guard,remaining=[word-a,word-b],nextWrap=base+t.poll.T3)


def extend(cut,guards,until):
    """Retain the N91 targets, without relying on either renewal at B29325."""
    if type(until) is not int or guards['through']!=old.END+t.B_MAX or until<guards['through']:
        raise ValueError('Different Timer3 or Timer5 horizon')
    result = {}
    for key in ('timer3','timer5'):
        base = cut[key]['wrap']
        word = guards[key]['target']
        original = checked(base,fg.AT,guards['through'],word)
        if any(guards[key][k]!=value for k,value in original.items()):
            raise ValueError('Invalid guard at B29324')
        result[key] = checked(base,fg.AT,until,word)
    return dict(at=fg.AT,through=until,**result)


def seam(previous,b,o,begin,end):
    for seq,rows,period,delay in zip((b,o),previous.calendar(),(t.poll.GRID,t.poll.WRAP),
                                     (t.B_MAX,t.O_MAX),strict=True):
        assert [x for x in rows if x[1]>=begin]==[x for x in seq if x[1]<=previous.END]
        assert max(f for _,f,_ in rows if f<begin)+delay<begin
        assert begin<=seq[0][1]<begin+period and end-period<seq[-1][1]<=end
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
    assert b[-1][1]+t.poll.GRID==end+1 and (b[-1][0]+1)%391==0


def coverage():
    b,o = calendar()
    seam(old,b,o,BEGIN,END)
    assert [r for r in b if r[0]%391 in (0,196)]==[(29325,old.END+1,280),(29521,10785498,267)]
    assert max(c for n,_,c in b if n%32)==410 and max(c for _,_,c in b)==498
    assert max(r[-1] for r in pairs())==578
    return b,o


def linked(root,archive):
    with patch.object(old,'LAST',LAST),patch.object(old,'calendar',calendar):
        return old.linked(root,archive)


def bounds(read,joined,times):
    carry,width = post.span.horizon(dict(compb=1917,overflow=2109))
    assert width==3995
    results = []
    for first in times:
        b,o = read(first-carry,first+21*v.FRAME+1246)
        one,pair = post.span.bounds((b,o),width)
        assert len(o) in (1,2) and len(b) in (4,5)
        assert pair[0] in {r[0] for r in joined}
        results.append([one,pair[0],pair[-1]])
    return results


def windows():
    return bounds(calendar,pairs(),TIMES)


def verify(traces,minimum,b,o,number,times,samples):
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
        pubs = [(n,at,ch) for n,at,ch,_ in data['published'] if b[0][0]<=n<=b[-1][0]]
        assert [n for n,at,ch in pubs]==[n for n,_,_ in b if n%32==0]
        assert all(bs[n-1][2]<at<bs[n-1][-1] and ch==(n//32-1)%3 for n,at,ch in pubs)
        for k,first in enumerate(times,number):
            off = 68+22*(k-15)
            assert [r[0]-v.C for r in data['received'][off:off+22]]==[first+v.FRAME*i for i in range(22)]
        checks.append([*(bs[n-1][-1]-bs[n-1][1] for n in samples),
                       max(bs[n-1][-1]-v.C-f for n,f,_ in b),max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert len(checks)==4 and checks==checks[:1]*4
    return checks[0]


def observed(traces,minimum):
    row = verify(traces,minimum,*calendar(),107,TIMES,(29325,29344,29376,29521,29562,29696))
    assert row==[274,485,488,261,404,485,731,740]
    return row


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==leases['through']==old.END and record['start']<BEGIN
    assert record['first']==list(old.TIMES) and old.TIMES[-1]+21*v.FRAME+post.span.TAIL<BEGIN
    assert leases['intervals']==[[fg.AT,old.END]]
    updated = extend(record['guard'],leases['guards'],END+t.B_MAX)
    b,o = coverage()
    joint = pairs()
    feature = b[29521-FIRST][1]
    assert TIMES[7]+21*v.FRAME+post.span.TAIL<feature<feature+t.B_MAX<TIMES[8]
    assert TIMES[-1]+21*v.FRAME+post.span.TAIL<END
    classes,minimum = linked(root,archive)
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],guard=updated,tail=o[-1],
                adc=[row for row in joint if row[0]%32==0],first=TIMES,windows=windows(),
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>old.END) for seq in (b,o)],
                classes=classes,minimumB=minimum,observed=observed(traces,minimum),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXTURNGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
