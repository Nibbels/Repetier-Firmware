"""X44 #3002/#1438 with early Timer1 returns. SOURCE 3002.zip 1438.zip."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_timer_chunks as chunks
from solo_timer_chunks import hold
from parallel.d import wrap_current as w, wrap18

CURVES = '8f898864a3e1eb39c01bc742f04fa8013547da682b88ad12a902222c75aab7dd'
ARM, RETREAT = 0x2ee0c, 0x3280c
SWITCH = {0x33018,0x116a0}
EARLY = 306


def registers(source,z,aliases):
    # The dictionary already uses wrap_current.images' old site names.
    def stores(addresses):
        return {p for p,(_,op,arg) in aliases.items() if p>=0x5094
                and op in ('out','sts','sbi','cbi')
                and int(arg.split(',')[0],0)+(0 if op=='sts' else 32) in addresses}
    assert stores({0x80,0x81,0x82,0x84,0x85,0x88,0x89}) == {
        0xe65a,0xe65e,0xe78e,0xe792,0xe850,0xe854,0xe90e,0xe912,
        0x359f6,0x359fa,0x359fe,0x35a02,0x35a06,0x35a10,0x35a16,
        0x36154,0x36158,0x36162,0x3616a,0x3616e}
    assert stores({0x6f}) == {0xe618,0xe786,0x359f2,0x3615c,0x36178,0x36e7e}
    assert stores({0x6e}) == {
        0xd9de,0xdaf8,0x1ec6e,0x2ee72,0x359e0,0x35aa8,0x3613c,0x3614e,0x36e82}
    assert stores({0xaa2}) == {
        0x7132,0x116a0,0x246e6,0x246f2,0x27754,0x27782,0x27830,0x3264e,0x32872,0x3307e}
    code = z.read(w.ROOT+'Repetier.ino.elf')[148:]
    for pc,data in {
            0x360ee:'109280001092820010926f0089e080938100',
            0x2ed78:'2091a20a211148c0',0xe632:'8091a20a882309f461c08091a20a893009f457c0',
            0x33016:'88e08093a20a',0x1169e:'87e08093a20a',0x3280a:'89e08093a20a',
            0xe608:'8091a20a8150863030f480916f008d7f80936f0024c0',
            0xe656:'88eb9be09093890080938800'}.items():
        assert code[pc:pc+len(data)//2].hex()==data
    for name in ('PrintJob.h','RF.cpp','HAL.cpp','Printer.cpp','Motion.cpp','ExtrusionOutput.h'):
        assert z.read(w.ROOT+'sketch/'+name).split(b'\n',1)[1] == (source/'Repetier'/name).read_bytes()
    header = z.read(w.ROOT+'sketch/PhysicalEClock.h').split(b'\n',1)[1]
    assert sha256(header).hexdigest()=='f447f1b6dc4189d4bbe3efcf36b2c488cd79ae1694802bf4f8d7eab59b9e64f1'


def bypass(graph,root,ins,target,loc=lambda x:x):
    # Inspect all exits before the gate. The two TOP bytes, and the
    # TIMSK1 read/AND/write, must not have a second predecessor in mid-sequence.
    gate, = (u for u in graph if u[0]==loc(0xe7a0))
    before = nx.subgraph_view(graph,filter_node=lambda u:u!=gate)
    nodes = nx.descendants(before,root) | {root}
    assert len(nodes)==280 and not any(u[-1] or u[0]==loc(ARM) for u in nodes)
    g = graph.subgraph(nodes)
    flags = {}
    for u in nx.topological_sort(g):
        prior = {0} if u==root else set().union(*(flags[v] for v in g.pred[u]))
        kind = {loc(0xe618):1,loc(0xe65e):2}.get(u[0],0)
        flags[u] = {state|kind for state in prior}
        if u[0]==loc(0xe618):
            assert {ins[v[0]][1] for v in nx.descendants(g,u)} <= {'rjmp','pop','out','reti'}
    assert {v for u in g if ins[u[0]][1]=='reti' for v in flags[u]} == {1,2}
    assert all(flags[u]=={0} for u in graph.pred[gate])
    for seq in ((loc(0xe612),loc(0xe616),loc(0xe618),loc(0xe61c)),(loc(0xe656),loc(0xe658),loc(0xe65a),loc(0xe65e))):
        for a,b in zip(seq,seq[1:]):
            assert {v[0] for u in g if u[0]==b for v in g.pred[u]} == {a}
    assert target(ins[loc(0xe61c)][2])==loc(0xe666)


def owners(ins,contexts,pc=lambda value:value):
    """Check ownership using 1f6acee1 names and the supplied PC mapping."""
    def hits(pc):
        found = [(ctx,u) for ctx in contexts.values() for u in ctx['graph'] if u[0][0]==pc]
        assert found
        return found

    def masked_to(ctx,start,pc,target=None):
        g = ctx['graph']
        seen,todo = set(),[start]
        while todo:
            u = todo.pop()
            if u in seen:
                continue
            seen.add(u)
            assert not u[1]
            if u[0][0]==pc:
                if target is not None:
                    assert ctx['calls'][u]==(target,0)
                continue
            assert g.out_degree(u)
            todo.extend(g[u])
        assert pc in {u[0][0] for u in seen} and nx.is_directed_acyclic_graph(g.subgraph(seen))

    for ctx,u in hits(pc(0x33018)):
        masked_to(ctx,u,pc(0x33026),pc(0x1ec84))
    for ctx,u in hits(pc(0x116a0)):
        masked_to(ctx,u,pc(0x116a8),pc(0x246ba))
    for entry in (pc(0x246ba),pc(0x1ec84)):
        ctx = contexts[entry,0]
        masked_to(ctx,ctx['entry'],pc(0x1eca0),pc(0x1ec1e))
    ctx = contexts[pc(0x1ec1e),0]
    masked_to(ctx,ctx['entry'],pc(0x1ec6e))
    for ctx,target in hits(pc(ARM)):
        g = ctx['graph']
        assert not target[1]
        cut = g.subgraph(u for u in g if u[0][0]!=pc(0x2ed78))
        assert not nx.has_path(cut,ctx['entry'],target)
        assert all(not u[1] for u in nx.ancestors(g,target) if pc(0x2ed78)<=u[0][0]<pc(ARM))
    assert ins[pc(0x2ed7c)][1]=='cpse' and ins[pc(0x2ee10)][1]=='ret'


def extra_curves(cumulative,ins,contexts,cost,closed,*,pc=lambda value:value,
                 shape=(680,107545)):
    # Called on wrap_current.foreground's first marked run. Retain all
    # five EEPROM costs, replace the arm charge, then reprice closed calls.
    switch=set(map(pc,SWITCH))
    assert len(contexts)==shape[0] and len(closed)==60
    assert {site for site,(_,op,_) in ins.items() if getattr(op,'extra',0)==w.A} == {pc(ARM)}
    assert sum(getattr(op,'extra',0)==4 for _,op,_ in ins.values()) == 5
    owners(ins,contexts,pc)

    def price(weights):
        class Mark(str):
            pass
        marked = ins.copy()
        for site in switch | {pc(ARM),pc(RETREAT)}:
            n,op,arg = ins[site]
            assert getattr(op,'extra',0)!=4
            name = Mark(op)
            name.extra = weights.get(site,0)
            marked[site] = (n,name,arg)
        charged = {}
        for key in closed:
            g,calls = contexts[key]['graph'],contexts[key]['calls']
            path = {}
            for u in nx.topological_sort(g):
                sub = charged[calls[u]] if u in calls else 0
                path[u] = sub+cost(marked[u[0][0]][1])+max((path[v] for v in g.pred[u]),default=0)
            charged[key] = max(path.values())
        row = cumulative(marked,contexts,cost,charged,limit=w.LIMIT)
        assert row['states']==shape[1]
        return row['maxForegroundClocksByOpenInstructionCount']

    raw = price({})
    marked = price({**dict.fromkeys(switch,hold.MARK),pc(ARM):hold.PENALTY,pc(RETREAT):hold.PENALTY})
    switched = [n-hold.MARK for n in marked]
    assert min(switched)>=0 and max(switched)==1041<hold.PENALTY<hold.MARK
    assert raw[0]==994 and raw[-1]==1349
    return raw,switched


def linked(source,arduino,native):
    original_vectors,original_foreground = w.vectors,w.foreground
    saved = {}

    def vectors(z,advance,irq,arm,aliases,tables):
        assert arm==ARM
        registers(source,z,aliases)
        sizes = set()

        def watch(g,ins):
            assert not {u[0] for u in g}.intersection(SWITCH | {RETREAT})
            sizes.add(len(g))
            return irq['admission_blocked_states'](g,ins)

        def timer1(g,root,ins):
            bypass(g,root,ins,irq['target'])
            saved['bypass'] = True
            return irq['timer1_exclusion'](g,root,ins)

        tools = dict(irq,admission_blocked_states=watch,timer1_exclusion=timer1)
        q,costs,curves = original_vectors(z,advance,tools,arm,aliases,tables)
        assert sizes=={r['states'] for r in q.values()} and saved['bypass']
        assert q[17]['admissionBoundaries']['entryToReturnWithoutAdmissionCycles']+w.ENTRY==EARLY
        saved.update(q={str(k):v for k,v in q.items()},advance=advance,curves=curves)
        return q,costs,curves

    def foreground(z,ctx,mask,irq,arm):
        cumulative = mask['cumulative']

        def inspect(ins,contexts,cost,closed,**kw):
            if getattr(ins[arm][1],'extra',0)==w.A:
                assert 'extra' not in saved
                saved['extra'] = extra_curves(cumulative,ins,contexts,cost,closed)
            return cumulative(ins,contexts,cost,closed,**kw)

        stats,fg = original_foreground(z,ctx,dict(mask,cumulative=inspect),irq,arm)
        r = saved['advance'].pending_admission_upper(saved['q'],stats)
        assert r['priorCoarseUpperCycles']+1006+w.A==5637
        assert r['charges']['oneForegroundBlackout']==1000 and 5637+9<16320
        saved['fg'] = fg
        return stats,fg

    with patch.multiple(w,vectors=vectors,foreground=foreground):
        normal = wrap18.run(source,arduino,native)
    proof = (*saved['extra'],saved['fg'],*saved['curves'])
    assert sha256(json.dumps(proof).encode()).hexdigest()==CURVES
    return proof,normal


def windows(proof):
    raw,switched,fg,fragment,prefix,suffix = proof
    assert all(len(c)==w.LIMIT+1 and list(c)==sorted(c) for c in (raw,switched))
    assert 0<=switched[0]<=switched[-1]<hold.PENALTY
    regular = wrap18.windows((fg,fragment,prefix,suffix))
    result = {}
    for key in ('direct','prior','ack'):
        normal = regular[key]
        b = normal['b']
        tail = 74 if key=='ack' else w.wrap.PREFIX
        base = 111+6+tail+(1132+b*690 if b else 0)-(w.GRID if key=='prior' else 0)
        cap = hold.bounded_returns(raw,b)
        active = base+suffix[1+b]+raw[1+b+1+cap+1]+cap*EARLY+wrap18.FINAL
        rows = []
        for case in normal['rows']:
            for path in case['returns']:
                # Each completed fresh T1 consumed at least two of these B.
                m = path['m']
                left = b-2*m
                assert left>=0
                j = hold.bounded_returns(raw,left)
                ks = case['a']+3+b-m+j
                assert max(ks,path['kF'],path['kT'])<=w.LIMIT
                # A switch rules out both foreground grants and hence a
                # final regular entry. Replace the last two regular terms.
                fixed = path['bound']-fg[path['kF']]-wrap18.FINAL
                rows.append(dict(a=case['a'],m=m,left=left,j=j,kSwitch=ks,
                                 bound=fixed+switched[ks]+j*EARLY))
        bound = max(active,normal['bound'],*(r['bound'] for r in rows))
        if bound >= (w.WRAP if key=='ack' else wrap18.DIRECT):
            raise ValueError('deadline not closed with early returns')
        result[key] = dict(regular=normal['bound'],active=active,new=rows,bound=bound)
    return result


def compose(proof,normal):
    # PhysicalEClock.h is pinned by registers(). A positive remainder
    # shorter than 30 must follow a whole 254, never another short tail.
    for final in range(1,255):
        wait = 254+final
        for expected in (254,final):
            part = min(wait,254)
            assert part==expected and 2<=part+1<=255
            wait -= part
        assert wait==0
    assert 2*230+255*64+1>w.WRAP+w.A
    assert 202+1<230 and 236+1402+2<2086
    assert 64*(256-192)-64==4032
    with redirect_stdout(sys.stderr):
        chunks.compare(*proof)  # includes the separate long-wait proof, I >= 30
    result = windows(proof)
    assert [result[k]['bound'] for k in ('direct','prior','ack')]==[3955,3576,15334]
    return dict(sha=normal['sha'],board=w.BOARD,conditional=True,releaseProof=False,
                curvesSha256=CURVES,bypassStates=280,entryAndReturn=EARLY,
                ticks18to254=result,legalLongWaitFrom30=[3946,3817,14779])


def run(source,arduino,native):
    return compose(*linked(source,arduino,native))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
