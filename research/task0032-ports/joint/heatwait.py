"""X44 #2995, when can a queued Timer1 overlap a HeatWait fault?

Keep the checked foreground, queue and heater object ownership assumptions.
A route in the control-flow graph alone does not establish a feasible trace.
"""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_fault as fault
import solo_irq_objects as objects
from solo_qual_xzaxis import origins

PUBLISH = 0x17076
PANEL,SCAN = 0x15da2,0x321e6
TARGETS = {p+2*i for p in (0x2b050,0x2b236,0x2b290) for i in range(4)}
TARGET_BYTES = set(range(0x2c8,0x2cc))|set(range(0x362,0x366))


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    for p in (0xbf26,0xbfac):
        assert [op(p-2),op(p)]==[('ldi','r24, 0x02'),('call','0x2780a')]
    for p,test in ((0xbec6,'.+2'),(0xc004,'.+4')):
        assert [op(p+d) for d in (-2,0,4,6)]==[
            ('ldi','r24, 0x00'),('call','0x9f90'),('and','r24, r24'),('brne',test)]
    assert [op(p) for p in (0x9fb2,0x9fd8,0x9fda,0x9fe0,0x9fe6,0x9fea,0x9ffe,0xa04a,
                             0xa04e,0xa06e)]==[
        ('ldi','r17, 0x00'),('mov','r17, r24'),('cpse','r24, r1'),('cli',''),
        ('lds','r24, 0x168f'),('cpse','r24, r1'),('ldi','r17, 0x01'),
        ('mov','r17, r24'),('ldi','r17, 0x00'),('mov','r24, r17')]
    assert [op(p) for p in (0x17070,0x17074,PUBLISH,0x27406,0x2847a,0x2847e,
                             0x28480,0x3b380,0xebec,0xebf0)]==[
        ('lds','r25, 0x168f'),('subi','r25, 0xff'),('sts','0x168f, r25'),
        ('sts','0x168f, r1'),('lds','r24, 0x168f'),('subi','r24, 0x01'),
        ('sts','0x168f, r24'),('sts','0x168f, r1'),('lds','r24, 0x168f'),('cpse','r24, r1')]
    assert [op(p) for p in (0xbf44,0xbf4a,0xbf50,0xbf52,0xbf54,0xbf74,0xbf8a,0xbfa2,0xbfa6)]==[
        ('std','y+51, r1'),('adiw','r24, 0x2b'),('adiw','r24, 0x08'),('std','y+4, r25'),
        ('std','y+3, r24'),('call','0xedda'),('call','0x9df2'),('call','0xedda'),('cpse','r24, r1')]
    for base,address in ((0xedfa,0x2c8),(0xee3a,0x362)):
        assert [op(base+i*2) for i in range(4)]==[
            ('ldi',f'r{i+18}, 0x{x:02x}') for i,x in enumerate((0,0,4,0x42))]
        assert [op(base+8+i*4) for i in range(4)]==[
            ('lds',f'r{i+22}, 0x{address+i:04x}') for i in range(4)]
        assert op(base+24)==('call','0x3bfbc')
    assert [op(p) for p in (0xee16,0xee18,0xee38,0xee56,0xee5a,0xeeb0,0xeeb6,0xeeb8,
                             0xeeba,0xeebc,0xeebe,0xeec0,0xeec2,0xeec4)]==[
        ('ldi','r28, 0x00'),('sbrc','r24, 7'),('ldi','r28, 0x01'),('sbrc','r24, 7'),
        ('ori','r28, 0x02'),('adiw','r26, 0x02'),('ld','r24, z'),('mov','r25, r28'),
        ('com','r25'),('and','r25, r24'),('ldi','r24, 0x01'),('breq','.+2'),
        ('ldi','r24, 0x00'),('st','z, r28')]
    assert [op(p) for p in (0x30d80,0x30d84,0x30d86,0x30d88,0x30d8a,0x32bae,
                             0x32bb2,0x32bb4,0x3309c,0x32cd4,0x32cd8,0x32cda)]==[
        ('lds','r24, 0x168f'),('and','r24, r24'),('breq','.+4'),('ldi','r24, 0x01'),
        ('ret',''),('call','0x30d80'),('and','r24, r24'),('brne','.+2'),
        ('call','0x273fe'),('lds','r24, 0x0a6a'),('cpi','r24, 0x06'),('brne','.+68')]


def occupied(ins,code):
    # Only the foreground can increase count. Retiring a valid slot
    # decrements a nonzero count. Keep the queue integrity premise.
    direct = {p for p,(_,name,_) in ins.items() if name=='sts' and
              fault.dms.axes.op(ins,p)[1].startswith('0x168f,')}
    assert direct=={PUBLISH,0x27406,0x28480,0x3b380}
    assert not any(({0x168f}|TARGET_BYTES)&s for s in objects.expected().values())
    irq = objects.irq
    edges = {}
    irq.audit(code,17,edges=edges)
    moving = fault.dms.axes.adc.MOVING
    assert moving[0xebf0]==0xebf2
    def reach(block):
        todo,seen = [(irq.VECTORS[17],())],set()
        while todo:
            u = todo.pop()
            if u[0] in block or u in seen:
                continue
            seen.add(u)
            todo.extend(v for v in edges[u] if moving.get(u[0],v[0])==v[0])
        return {u[0] for u in seen}
    assert {0x2d216,0x28454}<=reach(set())
    assert not {0x2d216,0x28454}&reach({0xebec})
    assert {0xec26,0xe7f6}<=reach({0xebec})


def wait(ins,code,graph):
    _,g,r,c = graph
    def back(end,stops):
        todo,seen = [end],set()
        while todo:
            p = todo.pop()
            if p in stops or p in seen:
                continue
            assert r[p] and len(seen)<150
            seen.add(p)
            todo.extend(r[p])
        return seen
    # A true result requires a successful queue test in the last
    # iteration. The result at 9fd8 can survive only on the zero edge.
    assert origins(code,graph,0xa06e,17)=={0x9fb2,0x9fd8,0x9ffe,0xa04a,0xa04e}
    assert g[0x9fd8]=={0x9fda} and g[0x9fda]=={0x9fdc,0x9fde} and g[0x9fdc]=={0xa04e}
    assert g[0x9fe6]=={0x9fea} and r[0x9fea]=={0x9fe6} and r[0x9fee]=={0x9fea}
    assert g[0x9fea]=={0x9fec,0x9fee}
    assert len(back(0xa04a,{0x9fee}))==11 and len(back(0x9ffe,{0x9fee}))==6
    assert back(0xa088,{0xa06e})==set(range(0xa070,0xa08a,2))
    assert not any('r24' in fault.dms.axes.op(ins,p)[1] for p in range(0xa070,0xa08a,2))
    assert g[0xa03c]=={0x9fcc} and r[0xa03c]=={0xa038}
    assert PUBLISH not in fault.ticket.reachable(graph,0x9fee,{0xa038})
    # Two immediate rejection edges and two waiting edges share one LDI.
    assert r[0xbf26]=={0xbf24} and r[0xbf24]=={0xbf20,0xbf38,0xc054,0xc062}
    for p in (0xbec6,0xc004):
        assert r[p+4]=={p} and r[p+6]=={p+4}
    assert r[0xbed0]=={0xbecc} and r[0xc010]=={0xc00a}
    span = back(0xbf24,{0xbed0,0xc010})
    assert len(span)==74 and PUBLISH not in span
    assert {p for p in span & c.keys() if PUBLISH in fault.ticket.reachable(graph,c[p],set())}=={
        0xbf32,0xc05c}
    assert c[0xbf32]==c[0xc05c]==0x2ddaa and c[0x13bf8]==0x22586
    assert r[0x17056]=={0x23292,0x22ed6,0xb930}
    # The call graph includes the continuation even when the body is
    # omitted. Both panel and scan routes survive the respective control.
    cut = (None,g,r,{k:v for k,v in c.items() if k!=0x13bf8})
    assert PUBLISH not in fault.ticket.reachable(cut,0x2ddaa,set())
    def publish(stops):
        return PUBLISH in fault.ticket.reachable(graph,0x2ddaa,stops)
    assert not publish({PANEL,SCAN}) and publish({PANEL}) and publish({SCAN})


def local(g,starts,gates=None):
    """Call continuations only. Each forced branch must be a real edge."""
    gates = gates or {}
    seen,todo = set(),list(starts)
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        if p in gates:
            assert gates[p] in g[p]
            todo.append(gates[p])
        else:
            todo.extend(g[p])
    return seen


def accepted(ins,code,graph,body):
    """No blocked -> unblocked transition while occupancy stays positive."""
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    # First two tests in the HeatWait arm. Failure restores SREG.
    assert [op(p) for p in (0x27814,0x27816,0x27850,0x27854,0x27858,0x2785c,0x27868)]==[
        ('cpi','r24, 0x02'),('breq','.+56'),('lds','r24, 0x0aa2'),('cpse','r24, r1'),
        ('call','0x1e684'),('cpse','r24, r1'),('out','0x3f, r28')]
    assert g[0x27856]==g[0x2785e]=={0x27868}
    assert [op(p) for p in (0x1e684,0x1e688,0x1e68a,0x1e68c,0x1e68e,0x1e692,0x1e694,
                             0x1e696,0x1e698,0x1e69a,0x1e69e)]==[
        ('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06'),('brcs','.+14'),
        ('lds','r25, 0x0a9d'),('ldi','r24, 0x01'),('cpi','r25, 0x07'),('brcc','.+6'),
        ('ldi','r24, 0x00'),('ret',''),('ret','')]
    def writes(path,addr):
        return {p for p in path if op(p)[0]=='sts' and op(p)[1].startswith(f'0x{addr:04x},')}
    def immediate(p,minimum):
        reg = op(p)[1].split(', ')[1]
        for q in r[p]:
            if op(q)[0]=='rjmp':
                q, = r[q]
            assert op(q)[0]=='ldi' and op(q)[1].startswith(reg+', ')
            assert int(op(q)[1].split(', ')[1],16)>=minimum
    assert not any({0xaa2,0xa9d}&s for s in objects.expected().values())
    for v in objects.irq.VECTORS:
        path = objects.irq.audit(code,v)[1]
        assert not writes(path,0xa9d)
        assert writes(path,0xaa2)==({0x246e6,0x246f2} if v==17 else set())
    terminal,phase = writes(body,0xaa2),writes(body,0xa9d)
    assert terminal=={0x246e6,0x246f2,0x7132,0x27754,0x27782,0x27830,0x116a0,
                      0x3264e,0x32872,0x3307e}
    assert phase=={0x274de,0x277cc,0x32b54,0x32d5a,0x156ec}
    for p in terminal:
        immediate(p,1)
    for p in phase-{0x32d5a,0x156ec}:
        immediate(p,7)
    # The only low stores require phase 1 or an empty queue. Neither
    # intervening helper can publish a slot under the empty observation.
    def chain(*pcs):
        for p,q in zip(pcs,pcs[1:]):
            assert r[q]=={p}
    chain(0x32d52,0x32d56,0x32d58,0x32d5a)
    chain(0x156ca,0x156ce,0x156d2,0x156d6,0x156da,0x156de,0x156e0,0x156e2,
          0x156e6,0x156ea,0x156ec)
    assert [op(p) for p in (0x32d52,0x32d56,0x32d58,0x156ca,0x156ce)]==[
        ('lds','r24, 0x0a9d'),('cpi','r24, 0x01'),('brne','.+4'),
        ('lds','r24, 0x168f'),('cpse','r24, r1')]
    for p in (0x156da,0x156e2):
        assert PUBLISH not in fault.ticket.reachable(graph,c[p],set())
    chain(0x277cc,0x277d0,0x277d4,0x277d8,0x277dc,0x277de)
    assert r[0x277e2]=={0x277dc,0x277de} and r[0x277e4]=={0x277e2}


def drain(ins,code,graph):
    """Every last publication would have a later wait for an empty queue."""
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    body = fault.ticket.reachable(graph,0x2ddaa,set())
    assert 0x9df2 in body and not {0xbf26,0xbfac} & body
    accepted(ins,code,graph,body)
    # Consider the innermost 13bf8 enclosing this publication, allowing
    # other calls to 13bf8 to return. The two sites call 17056 directly.
    publishers = {0x22ed6,0x23292}
    assert r[0x17056] & body == publishers and r[0x22586] & body == {0x13bf8}
    cut = (None,g,r,{k:v for k,v in c.items() if k!=0x13bf8})
    prep = local(g,[0x22586])
    assert PUBLISH not in prep
    assert {p for p in prep&c.keys() if p!=0x13bf8 and
            PUBLISH in fault.ticket.reachable(cut,c[p],set())}==publishers
    for p in publishers:
        assert r[p]=={p-2} and op(p-2)==('ldi','r24, 0x01') and c[p]==0x17056
    assert [op(p) for p in (0x1705a,0x1705e,0x1707a,0x1707c,0x17084,0x22eda,0x22ede,
                             0x22ee2,0x23296,0x23298,0x232a6)]==[
        ('lds','r25, 0x0aa2'),('cpse','r25, r1'),('and','r24, r24'),('breq','.+16'),
        ('ret',''),('cpse','r24, r1'),('lds','r24, 0x0aa2'),('cpse','r24, r1'),
        ('and','r24, r24'),('brne','.+2'),('ldi','r24, 0x02')]
    post = local(g,[0x17056],{0x1705e:0x17062,0x1707c:0x1707e})
    assert PUBLISH in post and {p for p in post if not g[p]}=={0x17084}
    assert {p for p in post if 'r24' in op(p)[1]}=={0x1707a}
    # Without a terminal, every remaining publish succeeds and the
    # planner returns 2. A non-returning planner cannot reach the fault.
    tails = local(g,publishers,{0x22eda:0x22edc,0x22ee2:0x22ee6,0x23298:0x2329c})
    assert len(tails)==716 and {p for p in tails if not g[p]}=={0x225f8}
    assert r[0x225c6]&tails=={0x232a8} and r[0x232a8]=={0x232a6}
    assert all(r[p]=={p-2} and 'r24' not in op(p)[1] for p in range(0x225c8,0x225fa,2))
    assert [op(p) for p in (0x225c6,0x225f8,0x13bfc,0x13bfe,0x13c1a,0x13c1c,0x13c1e,
                             0x13c20,0x13c22)]==[
        ('subi','r28, 0x91'),('ret',''),('and','r24, r24'),('brne','.+2'),
        ('ldi','r23, 0x00'),('ldi','r22, 0x00'),('ldi','r25, 0x00'),('ldi','r24, 0x00'),
        ('call','0x9f90')]
    assert g[0x13bf8]=={0x13bfc}
    move = local(g|{0x13c22:set()},[0x13bfc],{0x13bfe:0x13c02})
    assert 0x13c22 in move and all(g[p] and 0x13bfc<=p<=0x13c22 for p in move)
    assert all(r[p]=={p-2} for p in range(0x13c1c,0x13c24,2))
    assert all(g[p]=={p+2} for p in range(0x13c1a,0x13c22,2))
    # Zero arguments, zero terminal and commandsBlocked false remove
    # the three failed exits. The remaining return needs r17 nonzero.
    assert [op(p) for p in (0x9fa8,0x9faa,0x9fac,0x9fbe,0x9fcc,0x9fd0,0x9fd4,0xa010,
                             0xa012,0xa014,0xa016,0xa018)]==[
        ('cpi','r24, 0x01'),('cpc','r25, r1'),('brne','.+16'),('movw','r12, r22'),
        ('lds','r24, 0x0aa2'),('cpse','r24, r1'),('call','0x1e684'),('ldi','r24, 0x01'),
        ('cp','r12, r24'),('cpc','r13, r1'),('breq','.+54'),('cpse','r17, r1')]
    assert all(origins(code,graph,0xa012,i)=={0x9fbe} for i in (12,13))
    exitpath = local(g,[0x9f90],{0x9fac:0x9fbe,0x9fd0:0x9fd4,0x9fda:0x9fde,0xa016:0xa018})
    assert {p for p in exitpath if not g[p]}=={0xa088}
    assert r[0xa050]&exitpath=={0xa01a} and r[0xa01a]=={0xa018}
    assert 0xa088 not in local(g,[0x9f90],{0x9fac:0x9fbe,0x9fd0:0x9fd4,0x9fda:0x9fde,
                                          0xa016:0xa018,0xa018:0xa01c})


def participants(g):
    # Prior mask in Y+51. Follow the actual branches, allowing both
    # readings and every freshness and tolerance decision independently.
    results = set()
    for old in range(4):
        todo,seen = [(0xedda,None,None,None,None)],set()
        while todo:
            state = todo.pop()
            if state in seen:
                continue
            seen.add(state)
            p,hot,bed,mask,ret = state
            if p==0xee16:
                mask=0
            elif p==0xee38:
                mask=1
            elif p==0xee5a:
                mask|=2
            elif p==0xeebe:
                ret=1
            elif p==0xeec2:
                ret=0
            elif p==0xeec4:
                assert mask==int(hot)+2*int(bed)
                results.add((old,mask,ret))
                continue
            assert g[p]
            for q in g[p]:
                if p==0xeec0 and q!=(0xeec2 if old & ~mask else 0xeec4):
                    continue
                todo.append((q,q==0xee1c if p==0xee18 else hot,
                             q==0xee5a if p==0xee56 else bed,mask,ret))
    assert results=={(old,new,int(old&new==old)) for old in range(4) for new in range(4)}
    lost = sorted((old,new) for old,new,ret in results if not ret)
    assert len(lost)==7 and (3,1) in lost and (3,2) in lost
    return lost


def multiple(ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    assert r[0xbfac]=={0xbfaa} and r[0xbfaa]=={0xbfa6} and r[0xbfa6]=={0xbfa2}
    assert r[0xedda]=={0xbfa2,0xbf74} and r[0xbf78]=={0xbf74,0xbfbe}
    assert r[0xbfbe]=={0xbfbc} and r[0xbfba]=={0xbfa8}
    assert [op(p) for p in (0xbf48,0xbf4c,0xbf4e,0xbf70,0xbf72,0xbf9e,0xbfa0)]==[
        ('movw','r24, r28'),('std','y+2, r25'),('std','y+1, r24'),('movw','r24, r28'),
        ('adiw','r24, 0x01'),('movw','r24, r28'),('adiw','r24, 0x01')]
    assert [op(p) for p in (0xede8,0xeeae,0xeeb2,0xeeb4)]==[
        ('movw','r16, r24'),('movw','r26, r16'),('ld','r30, x+'),('ld','r31, x')]
    assert g[0xbfa6]=={0xbfa8,0xbfaa} and g[0xbfbe]=={0xbf78}
    assert [op(p) for p in range(0xeec6,0xeed6,2)]==[
        ('pop',f'r{i}') for i in (28,17,16,15,14,13,12)]+[('ret','')]
    # Identical input bits give the same comparison: the linked __gesf2
    # reads no memory. The two SBC-self instructions materialize carry.
    compare = fault.ticket.reachable(graph,0x3bfbc,set())
    assert len(compare)==40 and not any(op(p)[0] in ('in','lds','ldd','ld') for p in compare)
    assert [op(p) for p in range(0x3ba30,0x3ba38,2)]==[
        ('add','r25, r25'),('sbc','r0, r0'),('add','r21, r21'),('sbc','r26, r26')]
    assert not {p for p,(_,name,_) in ins.items() if name=='sts'
                and int(op(p)[1].split(',')[0],16) in TARGET_BYTES}
    for base in (0x2b050,0x2b236,0x2b290):
        for i in range(4):
            assert op(base+2*i)==('std',f'y+{10+i}, r{1 if base==0x2b050 else 12+i}')
    for p in (0xedda,0x8fb4,0x7146,0x1e684):
        assert not fault.ticket.reachable(graph,p,set()) & (TARGETS|{PUBLISH})
    # With a queue still occupied and no new publication, neither the
    # inactive branch nor the pressure discard can precede this T1.
    assert g[0x30d86]=={0x30d88,0x30d8c} and r[0x32bb6]=={0x32bb4}
    assert g[0x32bb4]=={0x32bb6,0x32bb8} and r[0x32cdc]=={0x32cda}
    assert g[0x32cda]=={0x32cdc,0x32d20}
    assert g[0x273fe]=={0x27400} and all(g[p]=={p+2} for p in range(0x27400,0x27406,2))
    stops = {PANEL,SCAN,0x32bb6,0x3309c,0x32cdc,0x277e4,0x2b4ca,0x2bd1c,0x2bd2e}
    def effects(skip):
        return fault.ticket.reachable(graph,0x9df2,skip)&(TARGETS|{PUBLISH})
    assert not effects(stops)
    # Opening any one of these paths restores a syntactic route to
    # target writes. A route is not sufficient to trigger an actual loss.
    for p in stops:
        assert effects(stops-{p}) & TARGETS
    return participants(g)


def check_graph(code,ins,irq,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0xbeca:'r25, r25',0x9fe6:'r24, 0x168e',
        0x9fea:'r24, r2',0xa06e:'r24, r16',0x17074:'r25, 0x01',0xee18:'r24, 6',
        0xee5a:'r28, 0x01',0xeebc:'r25, r25',0xeec4:'z, r25',0x30d86:'.+2',
        0x32cda:'.+66',0x3309c:'0x273fc'})
    graph = None,g,r,c
    occupied(ins,code)
    wait(ins,code,graph)
    drain(ins,code,graph)
    return dict(conditional=True,releaseProof=False,queuedReturn='0x2d216',
                singleRequeue='0x13bf8',queuedHeatWait=['M116'],
                participantLoss=multiple(ins,graph))


def check(archive,root):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    with patch.object(fault,'check_graph',partial(check_graph,code)):
        return fault.prepare(archive,root)


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(json.dumps(check(archive,root),sort_keys=True))
