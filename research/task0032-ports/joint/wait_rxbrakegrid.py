"""X44 #2995. Conditional Timer0 calendar from O7569 up to the flag of B28152."""
from pathlib import Path
import json
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruisegrid as prior, wait_rxsettle as base

t,v = prior.t,prior.v
BEGIN,END = 3572378,5178073
FIRST,LAST = 27760,28151
LEASE = 'a1c6a63c2c6ac0254ce1f8d8a1d3d0d4a595858ec2040daeb3f41df3ccfed03e'
PIN = '19a3cc116ee7cec528b8afd4ab029b80eb2f6dca4039e0426e3d56e7e8c8b46d'
SPECIAL = {27761:280,27776:493,27777:379,27808:495,27812:335,27840:498,27872:495,
           27875:407,27904:493,27905:379,27936:498,27937:335,27957:267,27968:495,
           28000:563,28032:496,28033:379,28062:404,28064:495,28096:495,28125:338,28128:498}


def calendar(begin=BEGIN,end=END):
    """Inclusive relative flag dates. The final overflow precedes B28152 by 64."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +3572378 through +5178073')
    b,o = [],[]
    for n in range(FIRST,LAST+1):
        f = v.BP+(n-v.B-1)*t.poll.GRID
        if begin<=f<=end:
            fee = SPECIAL.get(n,(339 if 2*n&4 else 270)+6*(n%39==0))
            b.append((n,f,fee))
    for n in range(7569,7668):
        f = base.wake.flag(n)
        if begin<=f<=end:
            o.append((n,f,80+5*((n-1)*3%125>=122)))
    return b,o


def pairs():
    """COMPB number, COMPB flag, preceding overflow number, combined own time."""
    b,o = calendar()
    by_flag = {f+64:(i,c) for i,f,c in o}
    rows = [(n,f,by_flag[f][0],fee+by_flag[f][1]) for n,f,fee in b if f in by_flag]
    assert len(rows)==len(o)-1 and [r[0] for r in rows]==list(range(FIRST,LAST+1,4))
    return rows


def coverage():
    b,o = calendar()
    for seq,old,period,delay in zip((b,o),prior.calendar(),(t.poll.GRID,t.poll.WRAP),
                                     (t.B_MAX,t.O_MAX),strict=True):
        assert [x for x in old if x[1]>=BEGIN]==[x for x in seq if x[1]<=prior.END]
        assert max(f for _,f,_ in old if f<BEGIN)+delay<BEGIN
        assert BEGIN<=seq[0][1]<BEGIN+period and END-period<seq[-1][1]<=END
        assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
    assert [n for n,f,fee in o if fee==85]==[7584,7625,7667]
    assert [x for x in b if x[0]%391 in (196,0)]==[(27761,3576538,280),(27957,4379354,267)]
    assert b[1][1]==prior.END+1 and b[-1][1]+t.poll.GRID==END+1==o[-1][1]+64
    assert (LAST+1)%391==0 and v.C+END+t.B_MAX<127771904
    assert max(fee for n,_,fee in b if n%32)==407
    joint = pairs()
    assert max(x[-1] for x in joint if x[0]%32)==415
    assert max(x[-1] for x in joint if x[0]!=28000)==578
    assert [x for x in joint if x[-1]>578]==[(28000,4555482,7629,643)]
    return b,o


def linked(root,archive):
    # Reuse the previous instruction filters and solver. Every service
    # in the new range still needs a complete path check on this binary.
    with patch.object(prior,'LAST',LAST),patch.object(prior,'calendar',calendar):
        assert all(prior.price(n)==c for n,f,c in calendar()[0])
        return prior.linked(root,archive)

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
        checks.append([*(bs[n-1][-1]-bs[n-1][1] for n in (27761,27776,27957,28000)),
                       max(bs[n-1][-1]-v.C-f for n,f,_ in b),max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert checks==[[274,485,261,552,569,768]]*4
    return checks[0]


def run(root,archive,traces,previous,lease):
    if not __debug__:
        raise ValueError('Enable assertions')
    load = base.load
    record = load('CRUISEGRID',previous.read_bytes(),PIN)
    guard = load('CRUISELEASE',lease.read_bytes(),LEASE)
    assert record['through']==prior.END and record['start']<=BEGIN
    cut = guard['cuts'][1]
    assert cut['at']==2245911<BEGIN and cut['through']>=END+t.B_MAX
    b,o = coverage()
    joint = pairs()
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],
                adc=[row for row in joint if row[0]%32==0],tail=o[-1],
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>prior.END) for seq in (b,o)],
                classes=linked(root,archive),observed=observed(traces),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXBRAKEGRID',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
