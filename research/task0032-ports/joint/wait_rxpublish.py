"""X44 #2995. Refine complete COMPB paths for the fixed 64-byte phase."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpoll as poll, wait_rxtick as tick

q,phase,batch = poll.q,tick.phase,tick.batch
QUIET = (270,270,339,345,270,270,339,339,493,381)
NORMAL = (306,306,492,498,306,306,492,492,529,417)
SHORT,POSITION = 0x4f4,0x4cc
FIRST,LAST = 25464,25473
CHANNELS = (13,15,12)


def anchors(ins):
    op = partial(q.steady.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xe006,'lds r24, 0x04f4','subi r24, 0xff','cpi r24, 0x27',
        'brlt .+2','rjmp .+728','sts 0x04f4, r24')
    row(0xe2ea,'sts 0x04f4, r1','ldi r24, 0x01','sts 0x04f3, r24','rjmp .-736')
    row(0xdf5e,'lds r24, 0x04f8','lds r25, 0x04fb','cpse r24, r25','rjmp .+6',
        'cpi r24, 0xfe','breq .+2','cbi 0x05, 4','lds r24, 0x04f9','lds r25, 0x04fb',
        'cpse r24, r25','rjmp .+6','cpi r24, 0xfe','breq .+2','cbi 0x0e, 2')
    row(0x35eca,'sts 0x04cc, r1')
    row(0xe042,'lds r17, 0x04cc')
    row(0xe106,'cpi r17, 0x02','brcs .+2','rjmp .+558','subi r17, 0xff',
        'sts 0x04cc, r17','mov r30, r17','ldi r31, 0x00','subi r30, 0xc9',
        'sbci r31, 0xe5','lpm r30, z','lds r24, 0x007b','sbrs r30, 3',
        'rjmp .+538','ori r24, 0x08','sts 0x007b, r24')
    row(0xe33a,'ldi r17, 0x00','rjmp .-560')
    writes = tick.poll.marker.writes
    assert writes(op,ins,SHORT)=={0xe012,0xe2ea}
    assert writes(op,ins,POSITION)=={0x35eca,0xe10e}
    assert writes(op,ins,0x4fb)=={0xdf88}


def flow(code,ins,cost):
    tick.anchors(ins)
    tick.pwm(code,ins,cost)
    op = partial(q.steady.op,ins)
    g,_ = phase.irq_graph(code,22)
    def chain(*pcs):
        for a,b in zip(pcs,pcs[1:]):
            assert set(g.pred[b,()])=={(a,())},hex(b)
    chain(0xe006,0xe00a,0xe00c,0xe00e,0xe010,0xe2ea,0xe2ee,0xe2f0,0xe2f4)
    chain(0xe00e,0xe012)
    assert set(g.pred[0xe016,()])=={(0xe012,()),(0xe2f4,())}
    assert phase.count(g,{0xe006})==1
    for p in (0xdf5e,0xdf70):
        chain(p,p+4,p+8,p+12,p+14,p+16)
    # From the load at publication to the update, r17 is only read.
    area = nx.descendants(g,(0xe042,())) & nx.ancestors(g,(0xe106,()))
    assert {p for p,_ in area if 'r17' in op(p)[1]}=={0xe058}
    assert op(0xe058)==('mov','r12, r17')
    assert all(not (op(p)[0]=='movw' and op(p)[1].startswith('r16,')) for p,_ in area)
    chain(0xe102,0xe106,0xe108,0xe10a,0xe33a,0xe33c)
    chain(0xe108,0xe10c)
    assert set(g.pred[0xe10e,()])=={(0xe10c,()),(0xe33c,())}
    chain(0xe10e,*range(0xe112,0xe11e,2),0xe120,0xe122)
    for pc in (0xe106,0xe10e,0xe120):
        restricted = nx.restricted_view(g,[(pc,())],[])
        assert (0xe27a,()) not in nx.descendants(restricted,(0xe042,()))
    assert phase.count(g,{0xe10e})==1
    fg = q.fault.fg.graph(code)
    assert 0x35eca not in tick.poll.reach(fg,tick.poll.direct.HEAD,set())
    assert all(0x35eca not in phase.timer.raw.audit(code,v)[1] for v in phase.timer.raw.VECTORS)
    assert tuple(code[0x1a37:0x1a3a])==CHANNELS


def slices(img):
    assert not any(img.initial[a] for a in (SHORT,POSITION,tick.COUNT,tick.COUNT+1))
    for n in range(391):
        cpu = batch.Piece(img)
        cpu.put(tick.COUNT,n,2)
        cpu.part(tick.LOAD,0xe006)
        assert cpu.get(tick.COUNT,2)==(n+1)%391
        assert (0xe000 in cpu.steps)==(n==195) and (0xe2da in cpu.steps)==(n==390)
    for n in range(39):
        cpu = batch.Piece(img)
        cpu.put(SHORT,n)
        cpu.part(0xe006,0xe016)
        assert cpu.get(SHORT)==(n+1)%39 and (0xe010 in cpu.steps)==(n==38)
    # Both comparisons are independent. Allow every latched byte in each.
    for value in range(256):
        cpu = batch.Piece(img)
        cpu.put(0x4fb,254)
        cpu.put(0x4f8,value)
        cpu.put(0x4f9,value)
        cpu.part(0xdf5e,0xdf82)
        assert not {0xdf6e,0xdf80}&set(cpu.steps)
    for i in range(3):
        cpu = batch.Piece(img)
        cpu.r[17] = i
        cpu.part(0xe106,0xe138)
        assert cpu.get(POSITION)==(i+1)%3 and (0xe10a in cpu.steps)==(i==2)
        assert 0xe122 not in cpu.steps
        assert (cpu.get(0x7b)&8 | cpu.get(0x7c)&7)==CHANNELS[(i+1)%3]


def cuts(n,level=3):
    """Forbidden sites. Level 0 recovers the earlier calendar without refinement."""
    if type(n) is not int or not FIRST<=n<=LAST or type(level) is not int or not 0<=level<=3:
        raise ValueError('Fixed phase B25464..B25473, refinement level 0..3')
    old = 2*(n-1)%256
    assert tick.EVERY==391 and n%391 not in (0,196)
    pub = n%32==0
    blocked = {0xdf24 if old==0 else 0xdf26,0xe148 if (old+2)&4 else 0xe14a,
               0xe040 if pub else 0xe042}
    if level>=1:
        blocked |= {0xe000,0xe2da,0xe010 if n%39 else 0xe012}
    if level>=2 and old==254:
        blocked |= {0xdf6e,0xdf80}
    if level>=3 and pub:
        assert n==25472 and (n//32-1)%3==0 and CHANNELS[1]&8
        blocked |= {0xe10a,0xe122}
    return frozenset(blocked)


def prices(g,start,ins,cost,target):
    from pwm_sample_state import edge_cycles
    tests = [0xe14e,0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc]
    quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,tests[0]+2,*(p+4 for p in tests[1:])}
    base = q.STOP|q.SYNC|{0xde68,0xdefc,0xe020}
    order = list(nx.topological_sort(g))
    sites = {u[0] for u in g}
    time = {(u,v):edge_cycles(ins,cost,target,u,v) for u,v in g.edges}
    @cache
    def longest(excluded):
        blocked = base|excluded
        assert blocked<=sites and len(order)==17013
        best = {start:8}
        returns = []
        for u in order:
            if u not in best or u[0] in blocked:
                continue
            if not g[u]:
                assert ins[u[0]][1]=='reti'
                returns.append(best[u]+cost('reti'))
            for v in g[u]:
                best[v] = max(best.get(v,0),best[u]+time[u,v])
        return max(returns)
    def series(extra,level):
        return tuple(longest(cuts(n,level)|extra) for n in range(FIRST,LAST+1))
    b = poll.calendar(63)['b']
    assert [r['n'] for r in b]==list(range(FIRST,LAST+1))
    assert series(set(),0)==tuple(r['cycles'] for r in b)
    assert series(quiet,0)==tuple(r['quiet'] for r in b)
    assert series(set(),3)==NORMAL and series(quiet,3)==QUIET
    stages = [longest(cuts(25472,j)|quiet) for j in range(4)]
    assert stages==[517,501,499,493]
    return stages


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Active assertions required')
    build = tick.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    slices(img)
    original,seen = poll.paths,[]
    def inspect(g,start,ins,cost,target):
        anchors(ins)
        tick.fault.reject_changes(anchors,ins,{0xe00c:'r24, 0x26',0xe2ea:'0x04f4, r24',
            0xdf6a:'r24, 0xff',0xdf7e:'.+4',0xe106:'r17, 0x01',0xe120:'r30, 2'})
        flow(code,ins,cost)
        seen.append(prices(g,start,ins,cost,target))
        return original(g,start,ins,cost,target)
    with patch.object(poll,'paths',inspect):
        report = poll.check(root,archive,traces)
    assert report['seed']['lastPublication']==25440 and report['seed']['priorSamples']==23
    stages, = seen
    return dict(archive=report['archive'],runs=report['traces'],first=FIRST,last=LAST,
                normal=NORMAL,quiet=QUIET,publication=stages,conditional=True,
                firstLateExcluded=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXPUBLISH',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
