"""X44 #2995. Foreground before B27175 with an active X segment and E demand."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfeed as feed, wait_rxmotionfg as former, wait_rxstop as stop
from joint import wait_rxwakecut as cut

front,sense,v = feed.front,former.sense,cut.v
CURVE = (219,221,223,225,227,229,233)
NEXT = 1176282
SIGN,UNUSED = 0x42b,0x431
GATES = {0x1ee12:0x1edf6,0x206e8:0x206ea,0x9468:0x946a,0x97c6:0x97c8,
         0x9376:0x937a,0x93ca:0x93cc,0x9384:0x9388,0x92c4:0x92c8}
SAMPLE = cut.sample


def fields(mem):
    if len(mem)!=8704 or mem[stop.FEATURE] or mem[SIGN]!=128 or mem[UNUSED]:
        raise ValueError('Expected clear feature bit, retired minimum and used opening')
    return dict(feature=0,high=128,unused=0,memory=cut.PIN,at=cut.AT)


def sample(meta,mem,regs):
    assert SAMPLE(meta,mem,regs)==19
    return fields(mem)


def replay(*args):
    rows = []
    def capture(meta,mem,regs):
        rows.append(sample(meta,mem,regs))
        return 19
    with patch.object(cut,'sample',capture):
        assert cut.replay(*args)['previous']==26998
    row, = rows
    return row


def window(raw):
    row = dict(feature=0,high=128,unused=0,memory=cut.PIN,at=cut.AT)
    if raw!=('WAIT_RXFIRSTCUT '+json.dumps(row,sort_keys=True)+'\n').encode():
        raise ValueError('Expected the bound cut after B26979')
    previous = v.B+1+(cut.AT-v.BP)//v.poll.GRID
    assert previous==26998 and previous%v.tick.EVERY==19
    assert stop.bound(19,176)==195
    assert previous+177==27175 and v.BP+(27175-v.B-1)*v.poll.GRID==NEXT
    return row


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0xd85c,'ldi r27, 0x80','sts 0x0428, r24','sts 0x0429, r25','sts 0x042a, r26','sts 0x042b, r27')
    row(0x22be0,'lds r18, 0x0431','and r18, r18','brne .+2','rjmp .+602','sts 0x0431, r1')
    row(0x22bfe,'ldi r26, 0x80','mov r11, r26','sts 0x0428, r8','sts 0x0429, r9',
        'sts 0x042a, r10','sts 0x042b, r11')
    row(0x2c7fc,'lds r27, 0x042b','sbrc r27, 7','rjmp .+88')
    row(0x1edfa,*(f'lds r{16+i}, 0x{0x428+i:04x}' for i in range(4)),
        'cp r1, r16','cpc r1, r17','cpc r1, r18','cpc r1, r19','brge .-30')
    row(0x1edf6,'ldi r24, 0x00','rjmp .+70')
    row(0x1ee40,'pop r29','pop r28','pop r17','pop r16','ret ')
    row(0x206e2,'call 0x1ede6','and r24, r24','brne .+2','rjmp .-142')
    row(0x2073a,'jmp 0x1ede6')
    row(0x9460,'call 0x2064a','mov r13, r24','and r24, r24','brne .+2')
    row(0x91ea,'mov r13, r1')
    row(0x929c,'cpse r13, r1','rjmp .+1286','mov r12, r1')
    row(0x92c4,'cpse r12, r1','rjmp .+1268')


def writers(ins,g,r,c,code):
    op = partial(front.fault.dms.axes.op,ins)
    writes = stop.tick.poll.marker.writes
    assert writes(op,ins,UNUSED)=={0x22bea}
    signed = {0xd86a,0x22c0e,0x2c858,0x2c960}
    assert writes(op,ins,SIGN)==signed
    chain = feed.grant.duty.chain
    chain(r,0xd85c,0xd85e,0xd862,0xd866,0xd86a)
    chain(r,0x22be0,0x22be4,0x22be6,0x22bea,0x22bee,0x22bf0,0x22bf2,0x22bf4,0x22bf6)
    assert r[0x22c02]=={0x22c00,0x22bf6}
    chain(r,0x22bfe,0x22c00)
    chain(r,0x22c02,0x22c06,0x22c0a,0x22c0e)
    assert not r[0x2c858] and not r[0x2c960]
    phase = stop.tick.phase
    raw = phase.timer.raw
    for vector in raw.VECTORS:
        pcs = raw.audit(code,vector)[1]
        assert pcs&(signed|{0x22bea})==({0x2c858,0x2c960} if vector==17 else set())
    timer,_ = phase.irq_graph(code,17)
    assert len(timer)==22101
    for u in timer:
        if u[0]==0x2c800:
            assert {p for p,_ in timer.pred[u]}=={0x2c7fc}
            assert {p for p,_ in timer[u]}=={0x2c802,0x2c804}
    negative = nx.subgraph_view(timer,filter_edge=lambda u,v:u[0]!=0x2c800 or v[0]==0x2c802)
    reachable = {p for p,_ in nx.descendants(negative,(raw.VECTORS[17],()))}
    assert 0x2c802 in reachable and not reachable&signed


def results(ins,g,r,c):
    """Negative minimum makes both exits from senseContextLocked return false."""
    chain,local = feed.grant.duty.chain,feed.grant.duty.local
    chain(r,0x1edfa,0x1edfe,0x1ee02,0x1ee06,0x1ee0a,0x1ee0c,0x1ee0e,0x1ee10,0x1ee12)
    chain(r,0x206e2,0x206e6,0x206e8)
    chain(r,0x9460,0x9464,0x9466,0x9468)
    chain(r,0x97c0,0x97c4,0x97c6)
    chain(r,0x93c4,0x93c8,0x93ca)
    for p,q in GATES.items():
        assert q in g[p]
    minimum = local(g,[0x1ede6],GATES)
    context = local(g,[0x2064a],GATES)
    assert not minimum&c.keys() and r[0x1ee40]&minimum=={0x1edf8}
    assert r[0x20728]&context=={0x20660} and g[0x2073a]=={0x1ede6}
    assert {p for p in context if not g[p]}=={0x1ee48,0x20730}
    assert context&c.keys()=={0x206b2,0x206e2}
    assert c[0x206e2]==0x1ede6
    edges = g|{0x9468:{0x946a},0x929c:{0x92a0}}
    graph = nx.DiGraph((p,q) for p in local(edges,[sense.SERVICE[0]],{}) for q in edges[p])
    assert 0x929c in graph and 0x92c4 in graph
    for start,end,calls in ((0x91ea,0x929c,{0x9204,0x96e2,0x970e,0x9762}),(0x92a0,0x92c4,set())):
        assert end not in nx.descendants(nx.restricted_view(graph,[start],[]),sense.SERVICE[0])
        middle = nx.descendants(graph,start)&nx.ancestors(graph,end)
        assert middle&c.keys()==calls
        for p in calls:
            inner = local(g,[c[p]],{})
            assert not inner&c.keys()
            middle.update(inner)
        assert all(not {'r12','r13'}&set(front.fault.dms.axes.op(ins,p)[1].split(', ')) for p in middle)


def prices(rows,ins,contexts,closed,sites,cost,target):
    from pwm_sample_state import edge_cycles
    anyq = former.moving(rows,ins,contexts,closed,sites,cost,target)
    main = contexts[sense.SERVICE]
    def solve(gates,short):
        @cache
        def walk(key,u,n,is_short=False):
            opening = int(u[1] and not u[2])
            if opening and not n:
                return 0
            ctx = contexts[key]
            child = ctx['calls'].get(u)
            p = u[0][0]
            assert p not in sites
            if child and child not in closed:
                entry = contexts[child]['entry']
                assert entry[1] and not entry[2]
                return cost(ins[p][1])+(rows[entry[0][0]][n-opening-1] if n>opening else 0)
            body = walk(child,contexts[child]['entry'],n-opening,p in sense.SHORT) if child else 0
            if not ctx['graph'][u]:
                assert key in closed and ins[p][1]=='ret'
                return cost(ins[p][1])
            gate = gates.get(p)
            if is_short and short:
                gate = {0x206bc:0x206c4,0x206e0:0x20732}.get(p,gate)
            return body+max(edge_cycles(ins,cost,target,u[0],v[0])+walk(key,v,n-opening,is_short)
                            for v in ctx['graph'][u] if gate is None or gate==v[0][0])
        return {u[0][0]:tuple(walk(sense.SERVICE,u,n) for n in range(1,8))
                for u in main['graph'] if u[1] and u[0][0] in anyq}
    raw = solve({},False)
    assert all(r==rows[p] for p,r in raw.items()) and raw.keys()==anyq.keys()
    unbound = solve({p:q for p,q in GATES.items() if p!=0x92c4},True)
    bound = solve(GATES,True)
    assert unbound[0x92aa]==(229,230,245,250,265,271,276)
    assert bound[0x92aa]==(57,58,73,78,93,99,104)
    return bound


def linked(root,archive):
    with patch.object(front.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = front.fault.prepare(archive,root)
    build = front.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    stop.gates(ins,g,r,c,code)
    assert stop.tick.pwm(code,ins,irq['cost'])==206
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x22be0:'r18, 0x0430',0x2c800:'r27, 6',
        0x1ee12:'.-28',0x206ea:'.-140',0x91ea:'r13, r2',0x929c:'r14, r1',0x92c4:'r13, r1'})
    writers(ins,g,r,c,code)
    results(ins,g,r,c)


def run(root,archive,traces,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    row = window(report.read_bytes())
    linked(root,archive)
    measured,curves = [],[]
    old,prior = front.dms.foreground,feed.refine
    def capture(rows,ins,labels,contexts,closed,sites,cost,target,cumulative):
        measured.append(prices(rows,ins,contexts,closed,sites,cost,target))
        return old(rows,ins,labels,contexts,closed,sites,cost,target,cumulative)
    def refine(combine,rows,arcs,stop,prices,profile):
        if prices[front.WAIT]==former.QUEUE:
            assert {feed.pressure.CLI,0x9d1c,0x9d1e,front.HEAT,feed.FEED}.isdisjoint(profile)
            active, = measured
            table = former.replace({p:r for p,r in prices.items() if p!=feed.pressure.CLI},
                                   active,former.QUEUE)
            curves.append(combine(rows,arcs,stop|(rows.keys()-profile),table))
        return prior(combine,rows,arcs,stop,prices,profile)
    with patch.object(front.dms,'foreground',capture),patch.object(feed,'refine',refine):
        base = feed.run(root,archive,traces)
    queued, = curves
    assert tuple(t for t,_ in queued)==CURVE and queued[0]==(219,['0x9338'])
    return dict(build=base['build'],queued=queued,cut=row,nextFeature=NEXT,
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Enable assertions')
    args = [Path(s).resolve() for s in sys.argv[2:]]
    if sys.argv[1]=='replay':
        print('WAIT_RXFIRSTCUT',json.dumps(replay(*args),sort_keys=True))
    elif sys.argv[1]=='check':
        print('WAIT_RXFIRSTFG',json.dumps(run(*args),sort_keys=True))
    else:
        raise ValueError('Expected replay or check')
