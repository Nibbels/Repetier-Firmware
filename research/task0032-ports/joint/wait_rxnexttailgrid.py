"""X44 #2995. B30498 through the clock before B30889, including B30849."""
from contextlib import redirect_stdout
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtailgrid as old

base,t,v,lease,post,core = old.base,old.t,old.v,old.lease,old.post,old.core
BEGIN,END = 14779034,old.END+391*t.poll.GRID
FIRST,LAST = 30496,30888
TIMES = (14836617,14930957,15021643,15108326,15186517,15264497,15353691,15426187,
         15505106,15595459,15671359,15769694,15890278,16008110,16158945,16250657,16372689)
PINS = {
    'TAILGRID':'6a53e99606c63600503ec34a989660aaba2e14832739e9bd26163d43510f6fbb',
    'TAILFG':'1494aba6b99fad2c343082500925a586896daf52827adda760104cbeb14b54f7',
}


def table():
    return core.dates(FIRST,LAST,8253,8351)


def calendar(begin=BEGIN,end=END):
    """Inclusive flag dates. Account separately for services pending at begin."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected inclusive dates from +14779034 through +16388825')
    return tuple([r for r in seq if begin<=r[1]<=end] for seq in table())


def pairs():
    b,o = calendar()
    rows = core.join(b,o)
    assert len(rows)==len(o) and rows[-1]==(30888,16384730,8351,356)
    return rows


def coverage():
    b,o = calendar()
    core.seam(old,b,o,BEGIN,END)
    assert [r for r in b if r[0]%391 in (0,196)]==[(30498,old.END+1,355),(30694,15590106,336)]
    assert max(c for n,_,c in b if n%32)==407 and max(c for _,_,c in b)==498
    assert max(r[-1] for r in pairs())==578
    assert [c for n,f,c in b if n%128==1]==[379,379,385]
    return b,o


def pwm(n,raw,longest):
    """Retain the six extra clocks of the modulo-39 update before excluding PWM paths."""
    if n%128!=1 or raw!=381+6*(n%39==0):
        raise ValueError('Unexpected PWM frame start')
    skip = base.cuts(n)
    return max(longest(skip|{x,y}) for x in (0xdf4e,0xdf6a) for y in (0xdf5c,0xdf7c))


def linked(root,archive):
    q = base.q
    img = q.steady.Image(archive)
    assert img.name=='2995' and img.z is not None
    def visit(g,start,ins,cost,target):
        from pwm_sample_state import edge_cycles
        t.pub.flow(img.code,ins,cost)
        t.pub.anchors(ins)
        assert len(g)==17013 and t.poll.paths(g,start,ins,cost,target)==(t.poll.NORMAL,t.poll.QUIET)
        tests = [0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc]
        quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,0xe150,*(p+4 for p in tests)}
        common = q.SYNC|q.STOP|quiet|{0xde68,0xe020}
        sites = {u[0] for u in g}
        edge = partial(edge_cycles,ins,cost,target)
        def finish(u):
            assert ins[u[0]][1]=='reti'
            return cost('reti')
        @cache
        def longest(skip):
            assert common|skip<=sites
            return t.comp.longest(g,start,edge,finish,common|skip)
        with patch.object(base,'LAST',LAST):
            for n,f,fee in calendar()[0]:
                limit = longest(base.cuts(n))
                if n%128==1:
                    limit = pwm(n,limit,longest)
                assert fee==limit,(n,f,fee,limit)
        minimum = old.graph.prefix(g,start,ins,cost)
        assert minimum==65
        return longest.cache_info().currsize,minimum
    with img.z, redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()),patch.object(q,'prices',visit):
        return q.linked(root,img)


def windows():
    return core.bounds(calendar,pairs(),TIMES)


def observed(traces,minimum):
    row = core.verify(traces,minimum,*calendar(),159,TIMES,(30498,30615,30654,30656,30694,30849,30888))
    assert row==[349,339,339,485,330,370,270,621,771]
    return row


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    assert record['through']==leases['through']==old.END and record['start']<BEGIN
    assert record['first']==list(old.TIMES) and old.TIMES[-1]+21*v.FRAME+post.span.TAIL<BEGIN
    assert leases['intervals']==[[13277923,13988569],[14019011,old.END]]
    updated = old.extend(record['guard'],leases['guards'],leases['intervals'][0][0],END+t.B_MAX,
                         begin=BEGIN,previous=old.END)
    b,o = coverage()
    joint = pairs()
    assert old.END+1+t.B_MAX<TIMES[0]
    feature = b[30694-FIRST][1]
    assert TIMES[8]+21*v.FRAME+post.span.TAIL<feature<feature+t.B_MAX<TIMES[9]
    assert TIMES[-1]+21*v.FRAME+post.span.TAIL<END
    classes,minimum = linked(root,archive)
    return dict(build=2995,start=BEGIN,through=END,compares=len(b),wraps=len(o),
                ticks=[row for row in b if row[0]%391 in (0,196)],guard=updated,pwm=b[30849-FIRST],
                adc=[row for row in joint if row[0]%32==0],first=TIMES,windows=windows(),
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>old.END) for seq in (b,o)],
                classes=classes,minimumB=minimum,observed=observed(traces,minimum),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXNEXTTAILGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
