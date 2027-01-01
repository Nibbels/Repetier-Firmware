"""X44 #3002 / #1438. Recompute fresh E, continuation and direct admission.

Run with assertions as parallel.d.arm_current SOURCE ARDUINO NATIVE.
Grant and PWM prices are explicit external inputs, not graph results.
"""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import current, first_e, first_e_arm

ENTRY = 8
SAMPLE, ARM, TX = 0x2edac, 0x2ee0c, 0xe802
BASE, EXTRA, LEAD = (0xe8d0, 0x2d45e), (0xe8d0, 0x2d504), (0xe8d0, 0x2d944, 0x312b2)
CALLS = {'base': BASE, 'extra': EXTRA, 'lead': LEAD}
INNER = {0x2d924:0x2d928, 0x2d938:0x2d93c, 0x2d950:0x2d954,
         0x2d96a:0x2d96c, 0x2ccb2:0x2ccd8}
# No brake/pause, occupied queue, no active line, regular task, clear lock.
PICKUP = {0xebf0:0xebf2, 0xecec:0xecf0, 0xecf4:0xecf8, 0x31372:0x31376,
          0x3137a:0x3137c, 0x313b0:0x313b2, 0x313b4:0x313b6,
          0x313b6:0x313ba, 0x313bc:0x313be}
# Both final flag tests free. As in joint/wait_activereturn the Z clock
# constraints exclude age saturation, idle restart and a late correction.
CLEAR = {0xe858:0xe85a, 0xe862:0xe864}
FUTURE = CLEAR | {0x30fec:0x30ff6, 0x28410:0x28412, 0x31010:0x31012, 0x31026:0x31028}


def select(g, choices):
    return nx.subgraph_view(g, filter_edge=lambda u,v: choices.get(u[0],v[0]) == v[0])


def openings(g, blocked, price, choices):
    """Bound each opening independently. A dead end before number 7 fails."""
    h = select(g, PICKUP | choices)
    start, = (u for u in g if u[0] == 0xec26 and u not in blocked)
    todo, seen = [(start,0,0)], {}
    rows = [0]*7
    while todo:
        u,k,t = todo.pop()
        assert t < 500 and u[0] not in (SAMPLE, ARM)
        if seen.get((u,k), -1) >= t:
            continue
        seen[u,k] = t
        if u != start and u not in blocked:
            assert k or u[0] == 0x313f0
            rows[k] = max(rows[k], t)
            k += 1
            if k == 7:
                continue
        assert h[u]
        todo.extend((v,k,t+price(u,v)) for v in h[u])
    assert (PICKUP|choices).keys() <= {u[0] for u,_ in seen}
    return tuple(rows)


def ends(g, root, price, entry=0):
    """Upper bound through the selected instruction's start on a DAG."""
    dist = {root:entry}
    for u in nx.topological_sort(g):
        if u in dist:
            for v in g[u]:
                dist[v] = max(dist.get(v,0), dist[u]+price(u,v))
    return dist


def motion(g, blocked, price, ins, irq):
    assert len(g) == 38223
    assert [ins[p][1] for p in INNER] == ['brne','brlt','cpse','breq','brlt']
    assert [irq['target'](ins[p][2]) for p in (0x2d45a,0x2d500,0x2d940,0x312ae)] == [
        0x2ed46,0x2ed46,0x31242,0x2ee12]
    assert ins[TX][1]=='cli' and ins[0x2d5f8][1]=='sbi'
    # Base and additional ECMP booking form one locked decision. Even
    # though the graph permits two calls, no A can run between them.
    base, = (u for u in g if u[0]==0x2d450)
    extra, = (u for u in g if u[0]==0x2d500)
    segment = (nx.descendants(g,base) & nx.ancestors(g,extra)) | {base,extra}
    assert nx.has_path(g,base,extra) and not any(u[-1] for u in segment)
    assert {u[0] for u in segment if ins[u[0]][1]=='sts' and '0x006E' in ins[u[0]][2]} == {ARM}
    for pc in (0x2d460,0x2d482,0x2d4e0,0x2d4f4,0x2d4f8,0x2d4fc):
        assert not nx.has_path(nx.subgraph_view(g,filter_node=lambda u:u[0]!=pc),base,extra)
    def operation(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    assert [operation(p) for p in (0x2d454,0x2d458,0x2d4f8,0x2d4fc,0x2ee0a,ARM)] == [
        ('lds','r22, 0x006e'),('sbrs','r22, 1'),('lds','r22, 0x006e'),('sbrc','r22, 1'),
        ('ori','r19, 0x02'),('sts','0x006e, r19')]
    assert [operation(p) for p in (SAMPLE,0x2edb2,0x2edc6,0x2ee04,0x2ee08)] == [
        ('in','r18, 0x26'),('cpi','r24, 0x02'),('ldi','r24, 0x02'),
        ('out','0x27, r24'),('out','0x15, r24')]
    assert {u[0] for u in g.pred[extra]} == {0x2d4fc}
    assert [operation(p) for p in (0x2d45e,0x2d460,0x2d480,0x2d482,0x2d4e0)] == [
        ('ldi','r18, 0x88'),('cpse','r15, r18'),('andi','r24, 0x30'),
        ('brne','.+2'),('brge','.+2')]

    def low(u,v,_):
        width, op, args = ins[u[0]]
        if op.startswith('br') and op!='break' and irq['target'](args)==u[0]+width:
            return 1
        return price(u,v)

    root = next(iter(g))
    view = select(g, INNER)
    origins = {u for u in g if u[0]==SAMPLE and u[1] in CALLS.values()}
    assert len(origins)==5 and origins <= blocked
    onward = set().union(*(nx.descendants(view,u) for u in origins))
    target, = (u for u in onward-blocked if u[0]==TX)
    assert {u[0] for u in view.pred[target]}=={0xe8f6}
    jump, = view.pred[target]
    assert {u[0] for u in view.pred[jump]}=={0xe8f4}
    assert {u[0] for u in view.pred[jump] if u not in blocked}=={0xe8f4}
    h = nx.DiGraph(view.subgraph((onward|origins) & (nx.ancestors(view,target)|{target})))
    armed = {u for u in h if u[0]==ARM}
    assert armed <= blocked and not origins & nx.ancestors(nx.restricted_view(h,armed,[]),target)
    left = nx.single_source_dijkstra_path_length(g,root,weight=low)
    right = nx.single_source_dijkstra_path_length(h.reverse(copy=False),target,weight=lambda v,u,d:low(u,v,d))
    assert right[jump]==2 and all(right[u]==3 for u in h.pred[jump])
    paths = {}
    for name,stack in CALLS.items():
        starts = [u for u in origins if u[1]==stack]
        writes = [u for u in armed if u[1]==stack]
        paths[name] = (min(left[u] for u in starts),min(left[u]+2 for u in writes),
                       min(right[u] for u in starts))
    assert paths == {'base':(449,458,337),'extra':(527,536,335),'lead':(520,529,235)}
    # From TCNT0 to rearm. The old OCR at delta 0/1 is not replaced.
    def durations(u,t):
        if u[0]==ARM:
            yield t+2
            return
        assert u in blocked and h[u] and t<64
        for v in h[u]:
            yield from durations(v,t+price(u,v))
    ready = sorted(set(d for u in origins for d in durations(u,0)))
    assert ready == [9,27,47,50] and max(ready)<64

    tail = g.subgraph(nx.descendants(g,target)|{target})
    assert set(tail)-blocked == {target} and len(tail)==386
    end, = (u for u in tail if not tail[u])
    assert ins[end[0]][1]=='reti'
    assert FUTURE.keys() <= {u[0] for u in tail}
    times = [ends(select(tail,c),target,price)[end]+5 for c in ({},CLEAR,FUTURE)]
    assert times == [501,499,487]
    direct = openings(g,blocked,price,{0xec8a:0xec8c,0xecc0:0xecc2})
    limit = openings(g,blocked,price,{0xecd6:0xecd8})
    assert direct == first_e.DIRECT and limit == first_e.LIMIT
    fresh = {0xe602:0xe608, 0xe638:0xe63a, 0xe71c:0xe720, 0xe724:0xe728, 0xe72e:0xe780}
    last, = (u for u in g if u[0]==0xe7a8)
    prefix = select(g.subgraph(nx.ancestors(g,last)|{last}),fresh)
    arrival = ends(prefix,root,price,ENTRY)
    slots = sorted(t for u,t in arrival.items() if u not in blocked)
    assert slots == [202,203,204]
    return dict(activation=paths, ready=ready, tail=times, direct=direct, limit=limit, fresh=slots)


def compa(g,price,ins):
    # Remove the only loop after verifying its unique entrance, then
    # charge seven extra DEC + taken BRNE on the through path.
    assert len(g)==224
    def at(pc):
        node, = (u for u in g if u[0]==pc)
        return node
    dec, back = at(0xda4c), at(0xda4e)
    assert {u[0] for u in g.pred[dec]}=={0xda4a,0xda4e}
    assert set(g.pred[back])=={dec}
    assert ins[0xda4a][2].split(';')[0].strip().lower()=='r18, 0x08'
    assert ins[dec[0]][1:] == ('dec','r18') and ins[back[0]][1]=='brne'
    assert price(back,dec)==2 and price(dec,back)==1
    choices = {0xda4e:0xda50, 0xda6c:0xda86, 0xda92:0xda9c, 0xd96e:0xd978, 0xd8fc:0xd918}
    h = select(g,choices)
    root,end = at(0xd8cc),at(0xda16)
    def cost(u,v,_=None):
        return price(u,v) + 21*(u==dec)
    assert nx.is_directed_acyclic_graph(h)
    assert all(len(g[u])==2 for u in g if ins[u[0]][1].startswith('br'))
    left = nx.single_source_dijkstra_path_length(h,root,weight=cost)
    samples = (0xd990,0xda80,0xdae8)
    assert all(ins[p][1]=='in' and '0x26' in ins[p][2] for p in samples)
    assert ins[0xd996][1]=='out' and '0x27' in ins[0xd996][2]
    ages = [left[at(p)] for p in samples]
    totals = [ends(h,root,cost,ENTRY)[at(p)]+ends(h,at(p),cost)[end]+5
              for p in (0xda24,0xda80)]
    spacing = [a+64*(n+1)+1 for a,n in zip(ages,(36,36,40),strict=True)]
    assert ages == [101,175,119] and totals == [145,231]
    assert spacing == [2470,2544,2744]
    return dict(sample=ages, spacing=spacing, empty=totals[0], pulse=totals[1])


def service(g,price,v,ins):
    t = ends(g,next(iter(g)),price,ENTRY)
    end, = (u for u in g if not g[u])
    assert ins[end[0]][1]=='reti'
    if v==25:
        read, = (u for u in g if u[0]==0x29f80)
        assert ins[read[0]][1]=='lds' and '0x00C6' in ins[read[0]][2]
        assert not nx.has_path(nx.restricted_view(g,[read],[]),next(iter(g)),end)
        return t[end]+5,t[read]+2
    return t[end]+5


def linked(irq,a,n):
    from pwm_sample_state import edge_cycles
    images = []
    for z in (a,n):
        elf = z.read(first_e.BOARD+'/build/Repetier.ino.elf')
        kind,pos,va,pa,size,used,flags,align = struct.unpack_from('<8I',elf,52)
        assert (kind,va,pa,size,flags)==(1,0,0,used,5)
        images.append(elf[pos:pos+size])
    first_e.stationary(a)
    step = a.read(first_e.BOARD+'/build/sketch/StepExecutor.cpp').decode()
    seq = step.split('Printer::extrusionOutput.addSteps(dir);')
    assert len(seq)==3 and 'if (forQueue && forward)' in seq[1]
    assert 'if (move->isXOrYMove() && Printer::extrusionCompensation.addDepositionStep())' in seq[1]
    saved = irq['admission_blocked_states']
    result = {}
    seen = set()

    def inspect(g,ins):
        root = next(iter(g))[0]
        v, = (i for i in irq['VECTORS'] if irq['target'](ins[4*i][2])==root)
        assert v not in seen and ins[4*v][1]=='jmp'
        seen.add(v)
        blocked = saved(g,ins)
        for pc in {u[0] for u in g}|{4*v}:
            end = pc+ins[pc][0]
            assert end <= min(map(len,images)) and images[0][pc:end]==images[1][pc:end]
        price = partial(edge_cycles,ins,irq['cost'],irq['target'])
        if v==17:
            result['motion'] = motion(g,blocked,price,ins,irq)
        elif v==21:
            result['compa'] = compa(g,price,ins)
        elif v in (23,25,26):
            result[{23:'ovf',25:'rx',26:'tx'}[v]] = service(g,price,v,ins)
        return blocked

    with patch.dict(irq['inventory'].__globals__, admission_blocked_states=inspect):
        report = irq['inventory'](a,first_e.BOARD)
    assert seen == set(report) == set(irq['VECTORS']) and report[17]['selfMask']
    assert all(not data['interruptOpenSites'] for v,data in report.items() if v!=17)
    assert (result['ovf'],result['rx'],result['tx']) == (85,(82,33),84)
    return result


def limits(proof, last, timer=True):
    """Sufficient TCNT1 ceilings at TX for all three initial E waits."""
    m, a = proof['motion'], proof['compa']
    probe, arm = map(min,zip(*(t[:2] for t in m['activation'].values()),strict=True))
    wait, pulse, turn = a['spacing']
    # Retained target: one waiting A before TX, full autonomous spacing.
    # Otherwise the first A itself is due at the replaced target.
    need = last+1
    t = 2996-need if timer else 65535
    result = {0:min(t, arm+min(pulse,turn)-4-need)}
    for rest in (36,40):
        fresh = probe+first_e_arm.flag_bounds(2,rest)[0]
        result[rest] = min(t, min(fresh,arm+wait)-4-need)
    if min(result.values()) < 0:
        raise ValueError('No sufficient nonnegative counter')
    return dict(c=result, basePlusCount=5998-need if timer else None)


def windows(proof):
    m, a = proof['motion'], proof['compa']
    due = max(first_e_arm.flag_bounds(old)[1] for old in range(256))
    assert due == 193 < min(t[2] for t in m['activation'].values())-3
    assert (proof['ovf'],*proof['rx'],a['empty']) == (
        first_e.OVF,first_e.RX,first_e.READ,first_e.EMPTY)
    assert sum(1 for _ in first_e.geometry())==16384
    direct = first_e.window(m['direct'],a['empty'],proof['tx'])
    # G and PWM below are requirements on the actual service path.
    rx,load = proof['rx']
    rows = {}
    for g,b,count in ((537,0,2),(392,333,3),(392,282,3)):
        first = proof['tx']+m['tail'][2]+g+b+2*bool(b)
        last = first+(count-1)*(rx+2)
        assert 1179 < last < 1532 and last+rx < count*640
        rows[f'{g}/{b}'] = dict(read=first+load,strictFrom=max(1,first+load-1279),
                                last=last,reti=last+rx,**limits(proof,last))
    # A new regular Timer1 can interrupt before any one RX, or none.
    # No fourth opening of that vector is used.
    def select_by(k):
        return proof['tx']+m['tail'][0]+392+k*rx+max(
            2*k if j>k else 2*j+m['fresh'][k-j] for j in range(k+2))
    first,second,third = map(select_by,range(3))
    assert first+load<=1280 and first<second<third<1532 and third+rx<1920
    return dict(flag=due, ifWarmPWM=direct, grantAndEarlyB=rows,
                immediateTimer1Grant392=dict(read=first+load,last=third,reti=third+rx,
                                               **limits(proof,third,False)))


def run(source,*archives):
    current.bind(archives)
    tools = Path(source).resolve()/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        assert sha256((tools/(name+'.py')).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(tools))
    try:
        irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
        with ZipFile(archives[0]) as a, ZipFile(archives[1]) as n:
            result = linked(irq,a,n)
        for name in set(first_e_arm.TOOLS)-{'irq-mask-cfg'}:
            assert Path(sys.modules[name].__file__).resolve()==tools/(name+'.py')
    finally:
        sys.path.pop(0)
    return dict(sha=current.CURRENT, measured=result, conditional=windows(result),
                firstGapOnly=True, runHistory=False, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
