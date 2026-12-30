"""X44 #2995. B30107 in N139 through the last clock before B30498."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxshiftgrid as old, wait_rxturngrid as core, wait_rxhighgrid as graph

base,t,v,lease,post = core.base,core.t,core.v,core.lease,core.post
BEGIN,END = 13173402,old.END+391*t.poll.GRID
FIRST,LAST = 30104,30497
TIMES = (13183006,13292802,13375588,13458174,13561339,13653726,13723321,13809509,
         13883015,13953062,14034310,14115354,14189380,14264081,14346172,14422552,
         14502423,14584626,14664147,14739060)
PINS = {
    'SHIFTGRID':'958a9970fccba612ad50501ee3054b6f6d710a2e5947fd040a675a1e485a609b',
    'SLOWFG':'0e16c5da53f295233c80df53009ce74d43d5df6004a4f167cf72394b21e88c0a',
}


def table():
    return core.dates(FIRST,LAST,8155,8253)


def calendar(begin=BEGIN,end=END):
    """Inclusive flag dates. Account separately for services pending at begin."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +13173402 through +14787289')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def pairs():
    b,o = calendar()
    rows = core.join(b,o)
    assert len(rows)==len(o) and rows[1]==(30108,13189850,8156,356)
    return rows


def extend(cut,guards,at,until,*,begin=BEGIN,previous=old.END):
    """Verify both register words across the overlap before extending the horizon."""
    if (type(until) is not int or type(at) is not int or cut['through']!=guards['through']
            or guards['through']!=previous+t.B_MAX or not cut['at']<at<begin or until<guards['through']):
        raise ValueError('Different Timer3 or Timer5 horizon')
    updated = {}
    for key in ('timer3','timer5'):
        base = cut[key]['nextWrap']-t.poll.T3
        word = guards[key]['target']
        original = core.checked(base,at,guards['through'],word)
        if (word<cut[key]['target'] or cut[key]['guard']<=at or
                any(guards[key][k]!=value for k,value in original.items())):
            raise ValueError('Invalid guard in previous interval')
        updated[key] = core.checked(base,at,until,word)
    return dict(at=at,through=until,**updated)


def coverage():
    b,o = calendar()
    core.seam(old,b,o,BEGIN,END)
    assert [r for r in b if r[0]%391 in (0,196)]==[(30107,old.END+1,349),(30303,13988570,342)]
    assert max(c for n,_,c in b if n%32)==407 and max(c for _,_,c in b)==498
    assert max(r[-1] for r in pairs())==578
    return b,o


def linked(root,archive):
    with patch.object(graph,'LAST',LAST),patch.object(graph,'calendar',calendar):
        return graph.linked(root,archive)


def windows():
    return core.bounds(calendar,pairs(),TIMES)


def observed(traces,minimum):
    row = core.verify(traces,minimum,*calendar(),139,TIMES,(30107,30108,30176,30240,30303,30336,30337,30432))
    assert row==[343,270,485,488,336,488,364,488,621,762]
    return row


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==leases['through']==old.END and record['start']<BEGIN
    assert record['first']==list(old.TIMES) and old.TIMES[-1]+21*v.FRAME+post.span.TAIL<BEGIN
    assert leases['intervals']==[[11676019,old.END]]
    updated = extend(record['guard'],leases['guards'],leases['intervals'][0][0],END+t.B_MAX)
    b,o = coverage()
    joint = pairs()
    assert b[30107-FIRST][1]-TIMES[0]==2748 and o[1][1]-TIMES[0]==6780
    feature = b[30303-FIRST][1]
    assert TIMES[9]+21*v.FRAME+post.span.TAIL<feature<feature+t.B_MAX<TIMES[10]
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
    print('WAIT_RXTAILGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
