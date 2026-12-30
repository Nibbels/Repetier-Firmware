"""X44 #2995. Costs after a rejected first-layer pressure observation."""
from functools import partial
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfirstfg as fg, wait_rxnextfg as nxt
from types import SimpleNamespace

feed,front,cut = fg.feed,fg.front,fg.cut
GATES = {0x91e2:0x91e6,0x929c:0x92a0,0x9344:0x9346,0x93b8:0x93ba}
PLAN = {0x22be6:0x22be8,0x22e5a:0x22e5c}
PLANNER = (170,171,173,175,177,179,180)
CURVE = (170,171,173,175,177,179,203)


def fields(mem):
    prior = nxt.fields(fg.fields(mem),mem)
    if mem[0x89a:0x89c]!=b'\xa1\x02' or struct.unpack_from('<ff',mem,0x2a1+35)!=(190.0,210.0):
        raise ValueError('Expected E0 at 190 C with target 210 C')
    return dict(**prior,current=190,target=210)


def sample(meta,mem,regs):
    assert fg.sample(meta,mem,regs)==fg.fields(mem)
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
    old = dict(feature=0,high=128,unused=0,memory=cut.PIN,at=cut.AT,samples=1)
    row = dict(**old,current=190,target=210)
    if raw!=('WAIT_RXREVOKECUT '+json.dumps(row,sort_keys=True)+'\n').encode():
        raise ValueError('Expected the checked cut with the E0 temperatures')
    prior = ('WAIT_RXNEXTCUT '+json.dumps(old,sort_keys=True)+'\n').encode()
    assert nxt.window(prior)==old
    return row,prior


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x32bae,'call 0x30d80','and r24, r24','brne .+2')
    row(0x30d80,'lds r24, 0x168f','and r24, r24','breq .+4','ldi r24, 0x01','ret ')
    row(0x32cd4,'lds r24, 0x0a6a','cpi r24, 0x06','brne .+68')
    row(0x27b9c,'lds r28, 0x089a','lds r29, 0x089b')
    row(0x27baa,'ldi r28, 0x00','rjmp .+184')
    row(0x27c3c,*(f'ldd r{18+i}, y+{35+i}' for i in range(8)),'call 0x3bc62',
        'andi r25, 0x7f','ldi r28, 0x01','ldi r18, 0x00','ldi r19, 0x00',
        'ldi r20, 0x00','ldi r21, 0x40','call 0x3b9ac','cp r1, r24','brge .+2',
        'rjmp .-188','mov r24, r28')
    row(0x91d0,'call 0x27b84','and r24, r24','brne .+2','rjmp .+638','call 0x2073e',
        'in r16, 0x3f','cli ','cpse r24, r1','rjmp .+630','call 0x1ebce','mov r13, r1')
    row(0x9458,'ldi r24, 0x00','rjmp .-638')
    row(0x929c,'cpse r13, r1','rjmp .+1286','mov r12, r1')
    row(0x92c4,'cpse r12, r1','rjmp .+1268','call 0x1ebce','out 0x3f, r17',
        'call 0x8b54','movw r20, r28','subi r20, 0xff','sbci r21, 0xff','call 0x1ee96')
    row(0x1ebdc,'lds r24, 0x0439','andi r24, 0xe3','ori r24, 0x03','sts 0x0439, r24')
    row(0x1eea2,'movw r28, r20')
    row(0x1eed6,'movw r26, r28','ld r0, z+','st x+, r0','dec r20','brne .-8')
    row(0x933e,'lds r24, 0x0439','andi r24, 0x03','breq .+2','rjmp .+1170')
    row(0x93b6,'and r12, r12','brne .+2','rjmp .+1220')
    row(0x22b14,'in r17, 0x3f','cli ')
    row(0x22be0,'lds r18, 0x0431','and r18, r18','brne .+2','rjmp .+602')
    row(0x22e56,'lds r11, 0x042b','sbrc r11, 7','rjmp .+50')
    row(0x22e90,'out 0x3f, r17','lds r24, 0x06b9','andi r24, 0xfe','sts 0x06b9, r24',
        'adiw r28, 0x18','ldd r22, y+63','sbiw r28, 0x18','and r22, r22')


def planner(ins,irq,g,r,c):
    """Count from the CLI through the first instruction after OUT SREG."""
    from pwm_sample_state import edge_cycles
    edge = partial(edge_cycles,ins,irq['cost'],irq['target'])
    op = partial(front.fault.dms.axes.op,ins)
    def walk(begin,end,gates,call=0):
        h = nx.DiGraph()
        todo = [begin]
        while todo:
            p = todo.pop()
            if p==end:
                continue
            assert p not in c or p==0x22b42 and c[p]==0x1e684 and call>0
            for n in g[p]:
                if gates.get(p,n)!=n:
                    continue
                if n not in h:
                    todo.append(n)
                h.add_edge(p,n,weight=edge((p,()),(n,()))+(call if p in c else 0))
        assert nx.is_directed_acyclic_graph(h)
        return h
    callee = walk(0x1e684,None,{})
    assert {k for k in callee if not callee[k]}=={0x1e69a,0x1e69e}
    assert all(op(k)[0]=='ret' for k in callee if not callee[k])
    sub = nx.dag_longest_path_length(callee)+irq['cost']('ret')
    assert sub==16 and r[0x22b16]=={0x22b14}
    assert r[0x22e5a]=={0x22e56} and r[0x22be6]=={0x22be4}
    assert r[0x22be4]=={0x22be0}
    h = walk(0x22b16,0x22e96,{},sub)
    assert nx.dag_longest_path_length(h)==199 and PLAN.items()<=set(h.edges)
    h = walk(0x22b16,0x22e96,PLAN,sub)
    assert {p for p in h if not h[p]}=={0x22e96}
    assert {p for p in set(h)|set(callee) if op(p)[0] in ('cli','sei','out')}=={0x22b16,0x22e90}
    assert 0x22e96 not in nx.descendants(nx.restricted_view(h,[0x22e90],[]),0x22b16)
    assert all('r17' not in op(p)[1] for p in set(h)|set(callee) if p!=0x22e90)
    costs = [nx.dag_longest_path_length(h)]
    p = 0x22e96
    for _ in range(6):
        n, = g[p]
        costs.append(costs[-1]+edge((p,()),(n,())))
        p = n
    assert tuple(costs)==PLANNER
    return tuple(costs)


def thermal(ins,g,r,c,img,files):
    grant = feed.grant
    order = partial(fg.v.w.job.mesh.ordered,files)
    order('TemperatureControl.cpp','bool TemperatureController::sampleForControl(',
          'const bool supported = updateCurrentTemperature(sample, &observation);',
          'void TemperatureController::clearTargetTemperatureState()', 'targetTemperatureC = 0;',
          'bool TemperatureController::setTargetTemperature(', 'targetTemperatureC = target;')
    order('PressureFeatures.cpp','bool senseThermalReady(', 'hotend.withinTargetTolerance(TEMP_TOLERANCE)',
          'const bool thermal = senseThermalReady(', 'const bool ready = thermal && senseForegroundReady();')
    order('Configuration.h','#define TEMP_TOLERANCE                      2.0f')
    order('Extruder.h','return fabs(targetTemperatureC - currentTemperatureC) <= tolerance;')
    assert {p:s.count('updateCurrentTemperature(') for p,s in files.items() if 'updateCurrentTemperature(' in s}=={
        'TemperatureControl.cpp':1,'Extruder.h':1,'TemperatureSensors.cpp':1}
    d = grant.d
    roots = {d.HEAD,*d.ENTRY.values()}-{d.ENTRY[104]}
    skip = grant.ack.NORMAL|front.MOTION|front.HOT|front.PAUSE|front.FAILURE
    # Without the feature tick, or with the busy queue and no pause.
    assert g[0x32bb4]=={0x32bb8,0x32bb6} and g[0x32cda]=={0x32cdc,0x32d20}
    assert r[0x1f166]=={0x3921a,0x38f84,0x39714,0x2b84e}
    assert r[0x2b168]=={0x10846,0xacca,0x10836,0xacda,0xab1a}
    for constraints in ({0x9f64:{0x9f6e}},{0x32bb4:{0x32bb8},0x32cda:{0x32d20}}):
        paths = grant.ack.paths((ins,g|{grant.TICK:{0x70e4}}|constraints,r,c),roots,skip)
        assert not paths&({0x1f166,0x2b168,0x35e86,0x35e8a}|r[0x1f166]|r[0x2b168])
        assert {0x27b84,0x91e0,0x9338,0x22b16}<=paths
    writes = fg.stop.tick.poll.marker.writes
    op = partial(front.fault.dms.axes.op,ins)
    assert writes(op,ins,0x89a)=={0x35e8a} and writes(op,ins,0x89b)=={0x35e86}
    assert all(not writes(op,ins,p) for p in range(0x2c4,0x2cc))
    routine = grant.duty.local(g,[0x27b84],{})
    assert {p for p in routine if not g[p]}=={0x27c80}
    assert r[0x27c66]=={0x27bac,0x27c62} and r[0x27bac]=={0x27baa}
    assert r[0x27c3c]=={0x27c38} and g[0x27c64]=={0x27baa}
    # Start just before the tolerance test, including the linked binary32 operations.
    for current,target in ((190,210),(190,0),(208,210),(212,210),(213,210)):
        cpu = fg.v.w.batch.Piece(img)
        cpu.word(28,0x2a1,2)
        cpu.mem[0x2c4:0x2cc] = struct.pack('<ff',current,target)
        cpu.part(0x27c3c,0x27c68)
        assert cpu.r[24]==int(abs(current-target)<=2)


def revoke(ins,g,r,c,code):
    local = feed.grant.duty.local
    op = partial(front.fault.dms.axes.op,ins)
    writes = fg.stop.tick.poll.marker.writes(op,ins,0x439)
    assert writes=={0x90be,0x910c,0x9126,0x9372,0x93e8,0x93fa,0x9434,0x98ce,0x1ebe4}
    raw = fg.stop.tick.phase.timer.raw
    for vector in raw.VECTORS:
        body = raw.audit(code,vector)[1]
        assert body&writes<={0x1ebe4}
        assert not body&{0x1f166,0x2b168,0x35e86,0x35e8a}
    assert r[0x1ebe4]=={0x1ebe2} and r[0x1ebe2]=={0x1ebe0}
    assert r[0x1ebe0]=={0x1ebdc}
    rev = local(g,[0x1ebce],{})
    assert {k for k in rev if not g[k]}=={0x1ebfa}
    assert 0x1ebfa not in local(g|{0x1ebe4:set()},[0x1ebce],{})
    start = fg.sense.SERVICE[0]
    def graph(extra):
        gates = fg.GATES|extra
        nodes = local(g,[start],gates)
        return nx.DiGraph((p,q) for p in nodes for q in g[p] if q==gates.get(p,q))
    def region(h,a,b):
        assert b not in nx.descendants(nx.restricted_view(h,[a],[]),start)
        return nx.descendants(h,a)&nx.ancestors(h,b)
    def expanded(points,calls):
        assert points&c.keys()==calls
        result = set(points)
        for pc in calls:
            fn = local(g,[c[pc]],{})
            assert not fn&c.keys()
            result.update(fn)
        return result
    h = graph({})
    assert GATES.items()<=set(h.edges)
    # Force the failed thermal test through the zero-return edge.
    route = graph({0x91d6:0x91d8})
    assert region(route,0x91d0,0x91e2)=={0x91d4,0x91d6,0x91d8,0x9458,0x945a,0x91de,0x91e0}
    assert g[0x91d8]=={0x9458} and g[0x945a]=={0x91de}
    # fg.results already checks r13 from the common zero store through 0x929c.
    h = graph({0x91e2:0x91e6,0x929c:0x92a0})
    assert c[0x92c8]==0x1ebce and c[0x92ce]==0x8b54 and c[0x92d8]==0x1ee96
    between = expanded(region(h,0x92c8,0x9344),{0x92ce,0x92d8})
    assert not between&writes
    assert {p for p in between if op(p)[0] in ('st','std')}=={0x1eeda}
    assert 0x93aa in nx.descendants(nx.restricted_view(h,[0x92c8],[]),start)
    h = graph({0x91e2:0x91e6,0x929c:0x92a0,0x9344:0x9346})
    last = expanded(region(h,0x92a0,0x93b8),{0x92c8,0x92ce,0x92d8})
    assert {p for p in last if 'r12' in op(p)[1]}=={0x92c4,0x93b6}
    final = graph(GATES)
    assert not {0x9460,0x9368,0x93c4,0x97c0}&set(final)


def linked(root,archive,sources):
    files = fg.v.w.job.sense.sources(sources)
    with patch.object(front.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = front.fault.prepare(archive,root)
    build = front.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    a = fg.v.w.batch.a.tx.w
    img = a.cold_boot.linked.Image(archive,a.image.BOARD)
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x1ebe2:'r24, 0x01',0x9458:'r24, 0x01',
        0x22e5a:'r11, 6',0x93b6:'r13, r13',0x27c5a:'r21, 0x41'})
    planner(ins,irq,g,r,c)
    thermal(ins,g,r,c,img,files)
    revoke(ins,g,r,c,code)


def run(root,archive,sources,traces,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    row,prior = window(report.read_bytes())
    linked(root,archive,sources)
    data = nxt.run(root,archive,traces,SimpleNamespace(read_bytes=lambda:prior),
                   extra=GATES,overrides={0x22b16:PLANNER})
    assert data['cut']==nxt.window(prior) and (data['begin'],data['end'])==(fg.NEXT,nxt.END)
    assert tuple(t for t,_ in data['refined'])==CURVE
    return dict(build=data['build'],cut=row,begin=cut.AT,end=nxt.END,queued=data['refined'],
                planner=PLANNER,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    args = [Path(s).resolve() for s in sys.argv[2:]]
    if sys.argv[1]=='replay':
        print('WAIT_RXREVOKECUT',json.dumps(replay(*args),sort_keys=True))
    elif sys.argv[1]=='check':
        print('WAIT_RXFIRSTREVOKE',json.dumps(run(*args),sort_keys=True))
    else:
        raise ValueError('Expected replay or check')

