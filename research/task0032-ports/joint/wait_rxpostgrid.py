"""X44 #2995. Timer0 calendar from O7666 through the last clock before B28543."""
from functools import cache
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostlease as lease, wait_rxcruisespan as span

prior,t,v = lease.grid,lease.grid.t,lease.grid.v
BEGIN,END = 5161626,lease.END
FIRST,LAST = 28148,28542
TIMES = (5178333,5333686,5489333,5612255,5727510,5883644,6013700,6226451,6393978,6510866,6625364)
PINS = {'BRAKEGRID':lease.ref.PINS['BRAKEGRID'],
        'POSTLEASE':'f7feb81805c0d96d5a7ae0bcec2b57a0c025e2bd01957a301b6bc7e5b94588f2'}


@cache
def table():
    with patch.object(prior.prior,'LAST',LAST):
        b = tuple((n,v.BP+(n-v.B-1)*t.poll.GRID,prior.prior.price(n)) for n in range(FIRST,LAST+1))
    o = tuple((n,prior.base.wake.flag(n),80+5*((n-1)*3%125>=122)) for n in range(7666,7765))
    return b,o


def calendar(begin=BEGIN,end=END):
    """Inclusive relative flag dates with complete own time, including RETI."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +5161626 through +6779609')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def pairs():
    b,o = calendar()
    by_flag = {f+64:(i,c) for i,f,c in o}
    rows = [(n,f,by_flag[f][0],fee+by_flag[f][1]) for n,f,fee in b if f in by_flag]
    assert len(rows)==len(o) and [r[0] for r in rows]==list(range(FIRST,LAST+1,4))
    return rows


def coverage():
    b,o = calendar()
    for seq,old,period,delay in zip((b,o),prior.calendar(),(t.poll.GRID,t.poll.WRAP),
                                     (t.B_MAX,t.O_MAX),strict=True):
        assert [x for x in old if x[1]>=BEGIN]==[x for x in seq if x[1]<=prior.END]
        assert max(f for _,f,_ in old if f<BEGIN)+delay<BEGIN
        assert BEGIN<=seq[0][1]<BEGIN+period and END-period<seq[-1][1]<=END
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
    assert [r for r in b if r[0]%391 in (0,196)]==[(28152,5178074,280),(28348,5980890,267)]
    assert o[1]==(7667,5178010,85) and b[4][1]==prior.END+1==o[1][1]+64
    assert b[-1][1]+t.poll.GRID==END+1 and (LAST+1)%391==0
    assert v.C+END+t.B_MAX<127771904
    assert max(c for n,f,c in b if n%32)==407 and max(c for _,_,c in b)==498
    assert max(c for _,_,_,c in pairs())==583
    return b,o


def linked(root,archive):
    # Reuse the complete COMPB graph and pruning rules of CRUISEGRID.
    with patch.object(prior.prior,'LAST',LAST),patch.object(prior.prior,'calendar',calendar):
        return prior.prior.linked(root,archive)


def windows():
    """Assume at most 2109 clocks of carry and unchanged 640-clock byte spacing."""
    carry,width = span.horizon(dict(compb=1917,overflow=2109))
    assert width==3995
    results = []
    for first in TIMES:
        end = first+21*v.FRAME+1246
        b,o = calendar(first-carry,end)
        one,pair = span.bounds((b,o),width)
        assert len(o)==1 and len(b)==4 and pair[-1]>=one
        assert pair[0] in {r[0] for r in pairs()}
        results.append([one,pair[0],pair[-1]])
    return results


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
        for k,first in enumerate(TIMES,66):
            off = 68+22*(k-15)
            assert [r[0]-v.C for r in data['received'][off:off+22]]==[first+v.FRAME*i for i in range(22)]
        checks.append([*(bs[n-1][-1]-bs[n-1][1] for n in (28152,28192,28320,28348)),
                       max(bs[n-1][-1]-v.C-f for n,f,_ in b),max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert len(checks)==4 and all(row==checks[0] for row in checks)
    return checks[0]


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==prior.END and record['start']<BEGIN and record['tail']==[7667,5178010,85]
    old,new = leases['cuts']
    assert old['at']<BEGIN and TIMES[0]+21*v.FRAME+span.TAIL<old['through']
    assert new['at']==lease.cut.AT<BEGIN and new['through']>=END+t.B_MAX
    b,o = coverage()
    joint = pairs()
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],
                adc=[row for row in joint if row[0]%32==0],first=TIMES,windows=windows(),
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>prior.END) for seq in (b,o)],
                classes=linked(root,archive),observed=observed(traces),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXPOSTGRID',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
