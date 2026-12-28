"""X44 #2995, Z wait and preceding correction attempt in the same Timer1.
Use the same three arguments and hypotheses as solo_tx_fg_start.
"""
from functools import cache, partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import solo_tx_fg_start as fg

chain, dms = fg.chain, fg.dms


def nested(ins,irq,archive):
    from pwm_sample_state import SKIP
    with ZipFile(archive) as z:
        reports = json.loads(z.read('task0032/irq-cpu.json'))['boards']['RF2000-X44']
    charges = {}
    for key,r in reports.items():
        if key != '17':
            assert not r['interruptOpenSites'] and not r['unresolvedOwnCpuCycles']
            charges[int(key)] = r['ownCpuBodyCycles'] + 10
    assert charges == {21:262,22:1567,23:87,25:86,26:90,32:111}
    seen,todo = set(),[4*v for v in charges]
    while todo:
        pc = todo.pop()
        if pc in seen:
            continue
        seen.add(pc)
        width,code,arg = ins[pc]
        if code in ('ret','reti'):
            continue
        assert code not in ('icall','eicall','ijmp','eijmp','xch','lac','las','lat')
        if code in ('call','rcall','jmp','rjmp') or code.startswith('br'):
            todo.append(irq['target'](arg))
            if code in ('jmp','rjmp'):
                continue
        todo.append(pc+width)
        if code in SKIP:
            todo.append(pc+width+ins[pc+width][0])
    assert len(seen) == 1218
    return seen,max(charges.values())


def bounds(g,start,ins,irq,slots,archive,*,observe=None):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    cycles = partial(edge_cycles,ins,irq['cost'],irq['target'])
    view = nx.subgraph_view(g,filter_edge=lambda u,v: dms.axes.adc.MOVING.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
    mask = irq['admission_blocked_states'](g,ins)
    wait = dms.retire.node(h,0xec26)
    nop = dms.retire.node(h,0xec24)
    assert op(nop[0]) == ('nop','') and set(h[nop]) == {wait} and cycles(nop,wait) == 1
    assert op(wait[0]) == ('cli','') and wait not in mask
    idle = nx.subgraph_view(h,filter_node=lambda u: u[0] != 0xebf0)
    # Pin all instructions of the arithmetic, direction tests, limit, wakeup
    # and pulse routines audited below, including relative branch operands.
    spans = ((0xec16,0xece6),(0x1fdfa,0x1fe88),(0x283e6,0x28452),
             (0x30ca2,0x30d7e),(0x30f4e,0x312a6))
    codes = {p:op(p) for p in sorted(ins) if any(lo <= p <= hi for lo,hi in spans)}
    assert sha256(str(codes).encode()).hexdigest() == 'fe964165d01d2ceea510a62776d9e2f7261efb09c37b85421e96e4784a151744'

    def segment(graph,a,b):
        vertices = nx.descendants(graph,a) & nx.ancestors(graph,b)
        return nx.DiGraph(graph.subgraph(vertices | {a,b}))

    def via(graph,a,b,pcs):
        assert nx.has_path(graph,a,b)
        for pc in pcs:
            cut = {w for w in graph if w[0] == pc}
            assert cut and not nx.has_path(nx.restricted_view(graph,cut,[]),a,b)

    first, = (u for u in nx.ancestors(h,wait) if u[0] == 0xec16)
    last, = (u for u in nx.descendants(idle,wait) if u[0] == 0x31060)
    before,after = segment(h,first,wait),segment(idle,wait,last)
    assert not nx.has_path(nx.restricted_view(h,[first],[]),start,wait)
    assert len(before) == 513 and len(after) == 311 and set(after)-mask == {wait}
    via(after,wait,last,(0xec28,0xec30,0xec38,0xec84,0xecd2,0xecda,
                         0x30fc4,0x30ff0,0x31000,0x31008,0x31010,0x31014))
    for graph in (before,after):
        assert nx.is_directed_acyclic_graph(graph)
        assert max(cycles(a,b) for a,b in graph.edges()) <= 5
    openings = [u[0] for u in before if u[-1]]
    assert sorted(openings) == list(range(0xec1c,0xec28,2))
    peers,charge = nested(ins,irq,archive)
    # One nested service per opening, including the resumed NOP and CLI.
    # This intentionally counts even the first SEI successor and all arms.
    elapsed = 5*(len(before)+len(after)) + len(openings)*charge
    assert 65535 + elapsed < 0x18e92 < 0x1000000

    # As in fg_state, ordinary indirect accesses stay in their own objects.
    watched = ({0x36,0x84,0x85,0xaa2,0x486,0x487,0x673,0x482,0x483}
               | set(range(0x208,0x20c)) | set(range(0x45e,0x462)) | set(range(0x46a,0x472)))
    def writes(pcs):
        hits = set()
        for p in pcs:
            code,arg = op(p)
            if code in ('out','sbi','cbi','sts'):
                addr = int(arg.split(',')[0],16) + (0 if code == 'sts' else 32)
                if addr in watched:
                    hits.add(p)
        return hits
    assert not writes(peers) and not writes({u[0] for u in after})
    for u in set(before) | set(after):
        assert ins[u[0]][1] not in ('st','std','xch','lac','las','lat')
    pulse_stores = {p+4*i for p in (0x3120c,0x31248,0x3127a) for i in range(4)}
    assert writes({u[0] for u in before}) == pulse_stores | {0x30d6a}
    pulse = dms.retire.node(before,0x311e8)
    via(before,pulse,wait,pulse_stores)
    assert not writes({u[0] for u in nx.ancestors(before,pulse)}) - {0x30d6a}
    # A pulse records -phase, so even phase=65535 cannot require saturation.
    # Otherwise, for a negative homed correction that reaches 0x31060,
    # terminal and scan were clear, the same delta was pending, OCF1A
    # could not be set and the same software limit could not have blocked.
    assert op(0x310b0) == op(0xec28) and op(0x310b8) == op(0xec30)
    assert op(0x31130) == op(0x31010) == ('sbic','0x16, 1')
    assert all(op(pc) == ('call','0x1fdfa') for pc in (0x311ac,0xecd2,0x31000))
    assert op(0x310c0) == op(0xec38) == op(0x30fc0) == ('lds','r24, 0x0673')
    assert op(0x3110a) == ('ldi','r24, 0x04') and op(0x30cdc) == ('mov','r29, r24')
    assert [op(p) for p in (0x30d6a,0x30d6e,0x30d72,0x30d74,0x30d76,0x31110)] == [
        ('sts','0x0673, r18'),('lds','r25, 0x0673'),('and','r25, r29'),
        ('ldi','r24, 0x01'),('cpse','r25, r29'),('cpse','r24, r1')]
    # Either Z was ready throughout, or the only possible write making
    # it ready also returned true to 0x31110.
    for ready in ({0x310c4:0x310c8},{0x310c4:0x310c6,0x31100:0x31102,0x31108:0x3110a,0x30d76:0x30d7a,0x31110:0x31112}):
        choices = {0x310b4:0x310b8,0x310bc:0x310c0,0x310f0:0x31128,
                   0x31130:0x31134,0x311b0:0x311b4} | ready
        reduced = nx.subgraph_view(before,filter_node=lambda u: u != pulse,
                                  filter_edge=lambda u,v: choices.get(u[0],v[0]) == v[0])
        via(reduced,first,wait,(0x310c8,0x31128,0x31134,0x3119a,0x3119c))
        assert not writes({u[0] for u in segment(reduced,first,wait)}) - {0x30d6a}
    # At 0x3119a the actual unsigned interval is zero-extended from 16
    # bits. Failure excludes 24-bit saturation already in this first test.
    assert [op(p) for p in range(0x3118e,0x3119a,2)] == [
        ('ldi','r27, 0x00'),('ldi','r26, 0x00'),('cp','r12, r24'),
        ('cpc','r13, r25'),('cpc','r14, r26'),('cpc','r15, r27')]
    assert [op(p) for p in range(0x28408,0x28410,2)] == [
        ('cpi','r18, 0x92'),('sbci','r19, 0x8e'),('sbci','r20, 0x01'),('cpc','r21, r1')]

    # Reuse the MOVING, empty queue, wait and sticky OCF1A cases
    # of solo_tx_timer_state. Keep every other decision unconstrained.
    def cost(choices):
        @cache
        def walk(u):
            if not h[u]:
                assert ins[u[0]][1] == 'reti'
                return 5
            values = []
            for v in idle[u]:
                if v in mask and choices.get(u[0],v[0]) == v[0]:
                    tail = walk(v)
                    if tail is not None:
                        values.append(cycles(u,v)+tail)
            return max(values,default=None)
        return walk(wait)
    fixed = {0x30f26:0x30f4a,0xe816:0xe822}
    def price(gates):
        return max(cost(fixed | gates | sticky) for sticky in ({0xe858:0xe85a},{0xe862:0xe866}))
    hot = {0xec3c:0xec3e}
    pos = hot | {0xeca2:0xeca4,0xecce:0xecd2,0x1fdfe:0x1fe00,0x30ffc:0x31000,0x28432:0x28436}
    neg = hot | {0xeca2:0xeca6,0xecce:0xecd0,0x1fdfe:0x1fe02,0x30ffc:0x30ffe,0x28432:0x28434}
    assert price(hot) == 630 and slots['dispatch'][0xec26][1] == {0:522}
    homed = neg | {0x1fe08:0x1fe0a,0x31052:0x3105c,0x28410:0x28412}
    cases = (price({0x30fc4:0x30fc6}),price(pos),price(neg | {0x1fe08:0x1fe48}),price(homed))
    assert cases == (409,624,592,625)
    if observe is not None:
        observe(ins,irq,price,pos,homed)
    bound = max(522,*cases)
    print('CMP_WAIT_CLOCKS',elapsed,cases,bound,flush=True)
    return {0xec24:{1:bound+1},0xec26:{0:bound}}


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert set(proof) == {0xec24,0xec26} and set(proof) <= set(dms.NULL)
    assert all(c.keys()==costs[p].keys() and all(t<=costs[p][j] for j,t in c.items())
               for p,c in proof.items())
    current = costs | proof
    rest = {k:b for k,b in remaining.items() if k[0] not in proof}
    selected = {k:b for k,b in remaining.items() if k[0] in proof}
    result = chain.check(selected,rows,prices,table | adjusted,short,{},current,gap,pending,
                         allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
    rest.update({k:b & selected[k] for k,b in result.items() if b & selected[k]})
    assert all(b and not b & ~remaining[k] for k,b in rest.items())
    print('CMP_WAIT',name,tx,first,len(selected),len(remaining),chain.counts(rest),
          sum(b.bit_count() for b in rest.values()),'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,current,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t = dms.moving.timer
    proofs = []
    def timer(*args):
        data = old_t(*args)
        proofs.append(bounds(*args,data[0],archive))
        return data
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',timer):
        fg.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
