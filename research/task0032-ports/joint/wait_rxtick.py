"""X44 #2995. No temperature tick from the second host grant through LF+1279."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import timer_phase as phase, wait_activepoll as poll
from joint import wait_rxascii as batch, wait_rxlease as lease

fault,host = poll.fault,batch.host
COUNT,TICK,EVERY = 0x4f5,0x4d0,391
LOAD,POST,CLEAR = 0xdfe6,0xe2e4,0x70dc
MARK,LAST = 114628895,114679215
END = LAST+batch.TAIL


def account(done,renewed,span,minimum):
    """Match distinct clears to prior posts. Allow one more partial B."""
    if (any(type(n) is not int or n<0 for n in (done,renewed,span,minimum)) or
            minimum==0):
        raise ValueError('Expected counts, duration and positive B cost')
    posted,counter = divmod(done,EVERY)
    if renewed!=posted:
        raise ValueError('Not all temperature posts accounted for')
    calls = 1+span//minimum
    if counter+calls>=EVERY:
        raise ValueError('Another temperature post no longer excluded')
    return dict(posted=posted,consumed=renewed,counter=counter,maxB=calls,
                maxCounter=counter+calls,additional=0,pending=False)


def prefix(data,record):
    """Use completed B and Timer5 writes before MARK, no subsequent service data."""
    first,previous,mark = (s['at'] for s in data['states'][:3])
    assert mark==MARK and mark-previous>240000
    assert [s['commands'] for s in data['states'][:3]]==[0,1,1]
    h,_ = host.before_reset()
    assert h.at_loop==poll.direct.HEAD and len(h.batches[1])==64
    assert data['sender'][1]==[mark+10000,h.batches[1].decode()]
    assert LAST==mark+10000+63*batch.STEP and h.batches[1][-1]==10
    b = [row for row in data['rows']['22'] if row[1]<mark]
    assert len(b)==25460 and all(t<=s<w<e<mark for t,s,w,e in b)
    assert all(a[-1]<z[1] for a,z in zip(b,b[1:]))
    assert b[0][0]==10345920 and b[EVERY-1][1]>first
    renew = [(t,p) for t,p,*_ in record[3] if t<mark]
    assert record[0]==10339106<first and len(renew)==65
    assert all(first<t and p==lease.AFTER==poll.RENEW+4 for t,p in renew)
    assert all(a[0]<z[0] for a,z in zip(renew,renew[1:]))
    posts = b[EVERY-1::EVERY]
    assert len(posts)==len(renew)
    assert all(row[-1]<t for row,(t,_) in zip(posts,renew,strict=True))
    assert posts[-1]==[114441664,114441665,114441748,114442008]
    assert renew[-1][0]==114459912 and b[-1][-1]==114626267
    return dict(beforeB=len(b),renewals=len(renew),lastPostB=len(posts)*EVERY,
                lastPostBy=posts[-1][-1],lastRenew=renew[-1][0])


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xde9a,'eor r1, r1')
    row(LOAD,'lds r24, 0x04f5','lds r25, 0x04f6','adiw r24, 0x01',
        'sts 0x04f6, r25','sts 0x04f5, r24','cpi r24, 0xc4','cpc r25, r1',
        'breq .+2','rjmp .+722','ldi r24, 0x01','sts 0x04d1, r24')
    row(0xe2d2,'cpi r24, 0x87','sbci r25, 0x01','brge .+2','rjmp .-724',
        'sts 0x04f6, r1','sts 0x04f5, r1','ldi r24, 0x01','sts 0x04d0, r24','rjmp .-744')
    row(poll.TICK,'push r28','lds r28, 0x04d0','and r28, r28','breq .+8',
        'sts 0x04d0, r1','call 0x2b740','mov r24, r28','pop r28','ret ')
    row(poll.RENEW,'sts 0x0128, r20')
    assert poll.marker.writes(op,ins,TICK)=={POST,CLEAR}
    assert poll.marker.writes(op,ins,COUNT)=={0xdff4,0xe2de}
    assert poll.marker.writes(op,ins,COUNT+1)=={0xdff0,0xe2da}
    assert poll.marker.writes(op,ins,0x128)=={poll.RENEW,0x36210}
    assert all(not {TICK,COUNT,COUNT+1}&s for s in poll.marker.objects.expected().values())


def pwm(code,ins,cost):
    """Unrestricted B graph. Every full return crosses the counter exactly once."""
    op = partial(fault.dms.axes.op,ins)
    g,sites = phase.irq_graph(code,22)
    start = phase.timer.raw.VECTORS[22],()
    end, = [u for u in g if not g[u]]
    assert len(g)==1077 and end==(0xe27a,()) and op(end[0])[0]=='reti'
    assert phase.count(g,{LOAD})==1 and phase.count(g,{POST})==1
    assert {u for u in g if u[0]==LOAD}=={(LOAD,())}
    for pc in (0xde9a,LOAD,0xe006):
        assert end not in nx.descendants(nx.restricted_view(g,[(pc,())],[]),start)
    for p,_ in nx.ancestors(g,(POST,())):
        name,arg = op(p)
        assert not name.startswith(('mul','fmul')) and not (name=='movw' and arg.startswith('r0,'))
        assert arg.split(',')[0]!='r1' or name=='push' or p==0xde9a
    # Match the entire two-way branch. The increment cannot be bypassed
    # to enter either the feature-only or the temperature-post tail.
    def chain(*pcs):
        for a,b in zip(pcs,pcs[1:]):
            assert set(g.pred[b,()])=={(a,())}
    chain(LOAD,0xdfea,0xdfee,0xdff0,0xdff4,0xdff8,0xdffa,0xdffc,0xdffe,
          0xe2d2,0xe2d4,0xe2d6,0xe2da,0xe2de,0xe2e2,POST,0xe2e8)
    chain(0xe2d6,0xe2d8)
    chain(0xdffc,0xe000)
    assert set(g.pred[0xe002,()])=={(0xe000,()),(0xe2e8,())}
    assert set(g.pred[0xe006,()])=={(0xe2d8,()),(0xe002,())}
    assert not {p for p in sites if op(p)[0]=='sei'}
    # Minimum only. One clock per instruction, two for the indicated
    # ATmega2560 operations. Omit admission and the final RETI entirely.
    def floor(u,v,d):
        name = op(u[0])[0]
        t = 1+int(name in ('push','pop','lds','sts'))
        assert t<=cost(name)
        return t
    minimum = nx.shortest_path_length(g,start,end,weight=floor)
    assert minimum==206
    return minimum


def foreground(code,ins,graph):
    _,g,r,c = graph
    poll.anchors(ins)
    poll.direct.anchors(ins)
    poll.ticks(graph)
    poll.chain(r,poll.TICK,0x70d4,0x70d8,0x70da,CLEAR,0x70e0)
    assert g[0x70da]=={CLEAR,0x70e4} and g[CLEAR]=={0x70e0}
    assert r[poll.MANAGE]=={0x70e0} and c[0x70e0]==poll.MANAGE
    assert not {poll.direct.HEAD,poll.TICK,CLEAR}&poll.reach(graph,poll.MANAGE,set())
    assert poll.direct.HEAD not in poll.reach(graph,poll.TICK,set())
    assert poll.RENEW not in poll.reach(graph,poll.TICK,{CLEAR})
    assert poll.RENEW not in poll.reach(graph,poll.RENEW+4,set())
    reachable = poll.reach(graph,poll.direct.HEAD,set())
    assert 0x3b158 in reachable and not {LOAD,POST}&reachable
    watched = {poll.TICK,CLEAR,LOAD,POST,poll.MANAGE,poll.RENEW,poll.direct.HEAD}
    for v in phase.timer.raw.VECTORS:
        pcs = phase.timer.raw.audit(code,v)[1]
        assert pcs&watched==({LOAD,POST} if v==22 else set())


def slices(img):
    """All reachable B counter values, with either old value of the Boolean."""
    assert not img.initial[TICK] and not any(img.initial[COUNT:COUNT+2])
    for n in range(EVERY):
        for old in (0,1):
            cpu = batch.Piece(img)
            cpu.put(COUNT,n,2)
            cpu.put(TICK,old)
            cpu.part(LOAD,0xe006)
            event = n+1==EVERY
            assert cpu.get(COUNT,2)==(n+1)%EVERY
            assert (POST in cpu.steps)==event and cpu.get(TICK)==int(old or event)
            cpu.pushreturn(0x36360)
            cpu.part(poll.TICK,0x36360,poll.MANAGE)
            assert not cpu.get(TICK) and (cpu.pc==poll.MANAGE)==bool(old or event)
            assert (CLEAR in cpu.steps)==bool(old or event)
    return 2*EVERY


def run(root,archive,traces,extra):
    if not __debug__:
        raise ValueError('Assertions required')
    host.methods()
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    anchors(ins)
    fault.reject_changes(anchors,ins,{0xdfee:'r24, 0x02',0xdff8:'r24, 0x87',0xe2d2:'r24, 0x86',
        0xe2d4:'r25, 0x02',0xe2de:'0x04f5, r24',POST:'0x04d1, r24',CLEAR:'0x04d0, r24',
        0x70da:'.+4',poll.RENEW:'0x0129, r20'})
    foreground(code,ins,(None,g,r,c))
    minimum = pwm(code,ins,irq['cost'])
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    cases = slices(img)
    runs = []
    for ms,(pin,_) in host.actual.PINS.items():
        d = host.actual.load(traces/f'pause-{ms}.json',pin)
        t = host.actual.load(extra/f't5-{ms}.json',lease.PINS[ms])
        runs.append(prefix(d,t))
    assert len(runs)==4 and runs==[runs[0]]*4
    old = runs[0]
    proof = account(old['beforeB'],old['renewals'],END-MARK,minimum)
    return dict(archive=fault.m.ARCHIVE,mark=MARK,end=END,minimumB=minimum,manage=False,
                cases=cases,runs=len(runs),**old,**proof,conditional=True,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXTICK',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
