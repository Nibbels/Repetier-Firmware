"""X44 #2995. Conditional Timer0 flag calendar after B27002. No Timer1 bound."""
from contextlib import redirect_stdout
from functools import cache, partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwaiting as prev, wait_rxpublish as pub, wait_rxcomp as comp

v,poll,q = prev.v,prev.poll,pub.q
BEGIN,END = 471154,1016537
FIRST,LAST = 27003,27135
PIN = '5f3db020769f5eb157870df90522fa98548fbda90c7d203fd1da0d69361afc5f'
B_MAX,O_MAX = 2528,16383
# General quiet profile, then the additional zero-bed invariant.
SPECIAL = {27008:(493,491),27009:(379,366),27027:(345,342),27040:(495,492),
           27062:(404,401),27066:(345,342),27072:(498,495),27104:(495,492),
           27105:(276,273),27125:(338,335)}


def calendar(begin=BEGIN,end=END,*,bed_zero=False,hot_not_one=False):
    """Inclusive flag interval relative to C. A carry-in needs an earlier begin."""
    if type(begin) is not int or type(end) is not int or not BEGIN<=begin<=end<=END:
        raise ValueError('Expected an inclusive interval from +471154 to +1016537')
    if type(bed_zero) is not bool or type(hot_not_one) is not bool or hot_not_one and not bed_zero:
        raise ValueError('The hotend refinement requires the zero-bed profile')
    b,o = [],[]
    for n in range(FIRST,LAST+1):
        f = v.BP+(n-v.B-1)*poll.GRID
        if begin<=f<=end:
            pair = SPECIAL.get(n,(339,336) if 2*n&4 else (270,267))
            fee = 364 if n==27009 and hot_not_one else pair[int(bed_zero)]
            b.append((n,f,fee))
    for n,f in enumerate(range(v.OP,end+1,poll.WRAP),v.O+1):
        if begin<=f:
            assert (n-1)*3%125<122
            o.append((n,f,80))
    return b,o


def prior(raw):
    rows = [r for r in raw.splitlines(keepends=True) if r.startswith(b'WAIT_RXWAITING ')]
    if len(rows)!=1 or sha256(rows[0]).hexdigest()!=PIN:
        raise ValueError('Expected the verified B27002 handoff')
    record = json.loads(rows[0].split(b' ',1)[1])
    assert record['build']==2995 and record['through']==prev.END==BEGIN-1
    old_b,old_o = prev.calendar()
    assert old_b[-1][:2]==(27002,467674) and old_o[-1][:2]==(7379,459418)
    b,o = calendar()
    assert old_b[-1][1]+record['timing']['compb']<=b[0][1]-poll.WARM
    assert old_o[-1][1]+record['timing']['overflow']<BEGIN
    assert b[0][1]==old_b[-1][1]+poll.GRID and o[0][1]==old_o[-1][1]+poll.WRAP
    assert len(b)==133 and len(o)==34 and b[-1][1]+poll.GRID==END+1
    assert b[-1][0]==LAST and o[-1]==(7413,1016474,80)
    assert v.C==120474342 and v.C+END+B_MAX<127771904
    assert poll.GRID+153+72-B_MAX>poll.WARM and B_MAX<poll.WRITE and O_MAX<poll.WRAP
    assert (FIRST-1)%32==26 and (FIRST-1)//32%3==0
    return record['through']


def cuts(n):
    if type(n) is not int or not FIRST<=n<=LAST:
        raise ValueError('Expected COMPB 27003..27135')
    old = 2*(n-1)%256
    assert pub.tick.EVERY==391 and n%391 not in (0,196)
    skip = {0xdf24 if not old else 0xdf26,0xe148 if 2*n&4 else 0xe14a,
            0xe040 if not n%32 else 0xe042,0xe010 if n%39 else 0xe012,0xe000,0xe2da}
    if old==254:
        skip |= {0xdf6e,0xdf80}
    if n%32==0:
        nxt = n//32%3
        assert pub.CHANNELS[nxt]&8
        skip |= {0xe10c if not nxt else 0xe10a,0xe122}
    if n%125 in (0,62):
        skip |= {0xdefa,0xdf0c if n%125 else 0xdf0e}
    else:
        skip.add(0xdefc)
    return frozenset(skip)


def frame(img):
    """All raw duties on each channel, including 1, plus both early returns."""
    cpu = pub.batch.Piece(img)
    for channel,duty in product(range(2),range(256)):
        cpu.put(0x7ec,0,2)
        cpu.put(0x7ec+channel,duty)
        cpu.put(0x4fb,0)
        cpu.put(0x88f,1)
        cpu.put(0x809,0)
        cpu.put(0x94,256,2)
        cpu.put(0x98,512,2)
        cpu.put(0x9a,512,2)
        cpu.put(0x38,0)
        cpu.part(0xdf3a,0xdf82,0xdc16)
        assert cpu.pc==0xdf82
        for i,(lease,rise,equal) in enumerate(((0xdbda,0xdf4e,0xdf6a),(0xdbfc,0xdf5c,0xdf7c))):
            value = duty if channel==i else 0
            assert cpu.get(0x4f8+i)==value&254
            assert (lease in cpu.steps)==bool(value)
            assert (rise in cpu.steps)==(value>=2) and (equal in cpu.steps)==(value<2)
    for ready,failed in ((0,0),(1,1)):
        cpu.put(0x88f,ready)
        cpu.put(0x809,failed)
        cpu.put(0x4f8,65535,2)
        cpu.part(0xdf3a,0xdf82,0xdc16)
        assert cpu.pc==0xdf82 and 0xdfa6 in cpu.steps and not cpu.get(0x4f8,2)
        assert not {0xdbda,0xdbfc,0xdf4e,0xdf5c}&set(cpu.steps)


def linked(g,start,ins,cost,target):
    from pwm_sample_state import edge_cycles
    assert len(g)==17013 and poll.paths(g,start,ins,cost,target)==(poll.NORMAL,poll.QUIET)
    pub.anchors(ins)
    op = partial(q.steady.op,ins)
    assert pub.tick.poll.marker.writes(op,ins,0x4f9)=={0xdf56,0xdfaa}
    assert [op(p) for p in (0xdbf4,0xdbf8,0xdbfa,0xdf50,0xdf54,0xdf56,0xdfaa)]==[
        ('lds','r25, 0x07ed'),('and','r25, r25'),('breq','.+32'),('lds','r24, 0x07ed'),
        ('andi','r24, 0xfe'),('sts','0x04f9, r24'),('sts','0x04f9, r1')]
    tests = [0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc]
    quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,0xe150,*(p+4 for p in tests)}
    base = q.SYNC|q.STOP|quiet|{0xde68,0xe020}
    edge = partial(edge_cycles,ins,cost,target)
    sites = {u[0] for u in g}
    def finish(u):
        assert ins[u[0]][1]=='reti'
        return cost('reti')
    @cache
    def longest(skip):
        assert base|skip<=sites
        return comp.longest(g,start,edge,finish,base|skip)
    frame_sites = cuts(27009)
    raw = longest(frame_sites)
    free = max(longest(frame_sites|{x,y}) for x,y in product((0xdf4e,0xdf6a),(0xdf5c,0xdf7c)))
    bed = frame_sites|{0xdbfc,0xdf5c}
    hot = [longest(bed|s) for s in ({0xdbda,0xdf4e},{0xdf4e},{0xdf6a})]
    assert (raw,free,hot)==(381,379,[354,366,364])
    for zero,narrow,heater in ((False,False,free),(True,False,max(hot)),(True,True,max(hot[::2]))):
        for n,f,fee in calendar(bed_zero=zero,hot_not_one=narrow)[0]:
            price = heater if n==27009 else longest(cuts(n)|({0xdf7c} if zero else set()))
            assert fee==price,(n,f,fee,price)
    return dict(raw=raw,quiet=free,zeroBed=hot)


def observed(traces):
    """Check the four runs only after deriving the prices. No input to calendar()."""
    b,o = calendar(bed_zero=True,hot_not_one=True)
    records = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        d = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        bs,os = d['rows']['22'],d['rows']['23']
        for n,f,fee in b:
            flag,start,write,end = bs[n-1]
            assert flag==v.C+f<=start<write<end and end-start<=fee
        for n,f,fee in o:
            flag,start,end = os[n-1]
            assert flag==v.C+f<=start<end and end-start==fee
        flag,start,_,end = bs[27009-1]
        rise, = [t-v.C for t,state in d['x4'] if start<=t<end and state]
        records.append([start-v.C,rise,end-v.C,end-start,
                        max(bs[n-1][-1]-v.C-f for n,f,_ in b),max(os[n-1][-1]-v.C-f for n,f,_ in o)])
    assert records==[[496392,496578,496756,364,558,703]]*4
    return records[0]


def run(root,archive,report,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    through = prior(report.read_bytes())
    cpu = pub.batch.a.tx.w.cold_boot.linked
    image = cpu.Image(archive,pub.batch.a.tx.w.image.BOARD)
    pub.slices(image)
    frame(image)
    img = q.steady.Image(archive)
    def visit(g,start,ins,cost,target):
        pub.flow(img.code,ins,cost)
        return linked(g,start,ins,cost,target)
    with img.z, redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()),patch.object(q,'prices',visit):
        heater = q.linked(root,img)
    b,o = calendar()
    return dict(build=2995,prior=through,through=END,compares=len(b),overflows=len(o),
                special=[row for row in b if row[0] in SPECIAL],heater=heater,observed=observed(traces),
                compbBy=B_MAX,overflowBy=O_MAX,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXTHERMAL20',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
