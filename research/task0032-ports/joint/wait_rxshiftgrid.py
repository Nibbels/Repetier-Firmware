"""X44 #2995. B29716 inside N123 through the last clock before B30107."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturngrid as old

base,t,v,lease,post = old.base,old.t,old.v,old.lease,old.post
BEGIN,END = 11567770,old.END+391*t.poll.GRID
FIRST,LAST = 29712,30106
TIMES = (11583797,11692288,11788744,11870952,11965721,12079932,12159992,12241341,
         12342390,12455622,12568365,12678861,12828706,12936445,13010707,13103963)
PINS = {
    'TURNGRID':'df332c223fb8521a5e2b7b0625996b6897c2fb2aabe0c631b4918296eced4f21',
    'TURNFG':'840261586a8efb03ac4e9a85ce221a687e1d2c84b03ad2e544db62d645661dce',
}


def table():
    return old.dates(FIRST,LAST,8057,8155)


def calendar(begin=BEGIN,end=END):
    """Inclusive flag dates. Account separately for services pending at begin."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +11567770 through +13185753')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def pairs():
    b,o = calendar()
    rows = old.join(b,o)
    assert len(rows)==len(o) and rows[1]==(29716,old.END+1,8058,360)
    return rows


def extend(cut,guards,at,until):
    """Use the first complete TURNFG sample after B29325, without renewal at B29716."""
    if (type(until) is not int or type(at) is not int or cut['through']!=guards['through']
            or guards['through']!=old.END+t.B_MAX or not cut['at']<at<BEGIN or until<guards['through']):
        raise ValueError('Different Timer3 or Timer5 horizon')
    updated = {}
    for key in ('timer3','timer5'):
        base = cut[key]['nextWrap']-t.poll.T3
        word = guards[key]['target']
        original = old.checked(base,at,guards['through'],word)
        if (word<cut[key]['target'] or cut[key]['guard']<=at or
                any(guards[key][k]!=value for k,value in original.items())):
            raise ValueError('Invalid guard at B29715')
        updated[key] = old.checked(base,at,until,word)
    return dict(at=at,through=until,**updated)


def coverage():
    b,o = calendar()
    old.seam(old,b,o,BEGIN,END)
    assert [r for r in b if r[0]%391 in (0,196)]==[(29716,old.END+1,280),(29912,12387034,267)]
    assert max(c for n,_,c in b if n%32)==407 and max(c for _,_,c in b)==502
    assert [r for r in pairs() if r[-1]>578]==[(29952,12550874,8117,582),(29984,12681946,8125,580)]
    return b,o


def linked(root,archive):
    with patch.object(old.old,'LAST',LAST),patch.object(old.old,'calendar',calendar):
        return old.old.linked(root,archive)


def windows():
    return old.bounds(calendar,pairs(),TIMES)


def observed(traces,minimum):
    row = old.verify(traces,minimum,*calendar(),123,TIMES,(29716,29812,29912,29952,29984,30048))
    assert row==[274,329,261,494,485,488,668,982]
    return row


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==leases['through']==old.END and record['start']<BEGIN
    assert record['first']==list(old.TIMES) and old.TIMES[-1]+21*v.FRAME+post.span.TAIL<BEGIN
    assert leases['intervals']==[[10037538,10785497],[10845612,old.END]]
    updated = extend(record['guard'],leases['guards'],leases['intervals'][0][0],END+t.B_MAX)
    b,o = coverage()
    joint = pairs()
    assert tuple(record['tail'])==o[1] and o[1][1]-TIMES[0]==357
    assert b[29716-FIRST][1]-TIMES[0]==421<v.FRAME
    feature = b[29912-FIRST][1]
    assert TIMES[8]+21*v.FRAME+post.span.TAIL<feature<feature+t.B_MAX<TIMES[9]
    assert TIMES[-1]+21*v.FRAME+post.span.TAIL<END
    classes,minimum = linked(root,archive)
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],guard=updated,overlap=o[1],
                adc=[row for row in joint if row[0]%32==0],first=TIMES,windows=windows(),
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>old.END) for seq in (b,o)],
                classes=classes,minimumB=minimum,observed=observed(traces,minimum),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXSHIFTGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
