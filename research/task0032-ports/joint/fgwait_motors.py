"""X44 #2995, Z wait versus the three calls to disableAllExtruders."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import fgwait, fgwait_scan, heatwait, timer_retire
from solo_qual_xzaxis import origins

fault, raw = fgwait.fault, fgwait.inhibit.irq
Z = set(range(0x46a,0x472))
E = set(range(0xa35,0xa39))
MOTION = {0x168b,0x168c,0x168f,0x856}
SITES = {0xa70c:(2,3),0xa70e:(1,),0xa710:()}
RETIRE = {(0x31464,0xa710):(1,290),(0x28454,0xa70e):(0,414)}
PAIRS = {(pc,p) for pc in (0xec24,0xec26) for p in SITES} | set(RETIRE)


def stores(op,path,addresses):
    return {p for p in path if op(p)[0]=='sts' and int(op(p)[1].split(',')[0],16) in addresses}


def chain(r,*pcs):
    for p,q in zip(pcs,pcs[1:]):
        assert r[q]=={p}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    for i in range(8):
        assert op(0x7d98+i*4)==('sts',f'0x{0x46a+i:04x}, r1')
    for p in (0x7d7e,0x7dc8,0x7eb8):
        assert [op(p),op(p+4)]==[('call','0x16ad0'),('and','r24, r24')]
    assert [op(p) for p in (0x7d7c,0x7d84,0x7db8,0x7dce,0x7eae,0x7ebe,0x7ece,
                            0x169dc,0x169de,0x1ec00,0x1ec02,0x1ec06,0x1ec1a)]==[
        ('cli',''),('brne','.+2'),('out','0x3f, r28'),('brne','.+2'),('call','0x169d8'),
        ('breq','.+94'),('jmp','0xa70c'),('cli',''),('call','0x1ebfc'),('ldi','r30, 0x6a'),
        ('ldi','r31, 0x0a'),('std','z+49, r1'),('st','z, r1')]
    assert [op(p) for p in (0x16ad0,0x16ad4,0x16ad6,0x16ad8,0x16ada,0x16adc,0x16ade,
                            0x16ae0,0x16ae2,0x16ae4,0x16ae6,0x16ae8,0x16aec,0x16aee,
                            0x16af0,0x16af4,0x16af6,0x16b28)]==[
        ('lds','r25, 0x0aa2'),('ldi','r24, 0x01'),('and','r25, r25'),('breq','.+8'),
        ('cpi','r25, 0x0a'),('breq','.+4'),('ldi','r24, 0x00'),('ret',''),('ret',''),
        ('sbiw','r24, 0x00'),('breq','.+64'),('lds','r18, 0x0a6a'),('cpi','r18, 0x0a'),
        ('brcc','.+8'),('lds','r18, 0x0a9b'),('and','r18, r18'),('breq','.+48'),('ret','')]
    assert [op(p) for p in (0x246e4,0x246e6,0x246f0,0x246f2,0x1a10a,0x1a10c,0x1a10e,
                            0x1a110,0x1a112)]==[
        ('ldi','r24, 0x02'),('sts','0x0aa2, r24'),('ldi','r24, 0x01'),('sts','0x0aa2, r24'),
        ('ldi','r24, 0x01'),('cpi','r29, 0x01'),('brne','.+2'),('ldi','r24, 0x02'),
        ('sts','0x0a6a, r24')]
    assert [op(p) for p in (0xa70c,0xa70e,0xa710,0xa712,0xa716,0xa718,0xa71a,0xa736,
                            0xa73a,0xa740,0xa742,0xa7b2,0xa7b4,0xa7ae,0xa7b0)]==[
        ('push','r28'),('in','r28, 0x3f'),('cli',''),('call','0x16ad0'),('and','r24, r24'),
        ('brne','.+2'),('rjmp','.+150'),('call','0x1ec84'),('call','0x16ae4'),
        ('out','0x3f, r28'),('in','r24, 0x3f'),('out','0x3f, r28'),('rjmp','.-8'),
        ('pop','r28'),('ret','')]


def zero_z(op,h):
    """Preservation of target == applied == 0 even with a nonempty queue."""
    gates = {0x2938c:0x2938e,0x2d8ac:0x2d8ae,0x310f0:0x310f2,0xec84:0xec86}
    expected = [0x293e4,0x2d8f8,0x3127a,0xecd2]
    def preds(p):
        return {v[0] for u in h if u[0]==p for v in h.pred[u]}
    for p,q in ((0x246e4,0x246e6),(0x246f0,0x246f2),(0x1a10a,0x1a10c),
                (0x1a10c,0x1a10e),(0x1a10e,0x1a110)):
        assert preds(q)=={p}
    assert preds(0x1a112)=={0x1a10e,0x1a110}
    for base,test,reg in ((0x29364,0x2938c,20),(0x2d870,0x2d8ac,20),
                          (0x310c8,0x310f0,8),(0xec4c,0xec84,24)):
        src = 20 if base==0xec4c else 24
        assert [op(base+i*4) for i in range(8)]==[
            ('lds',f'r{(reg if i<4 else src)+i%4}, 0x{0x46a+i:04x}') for i in range(8)]
        sub = base+32
        if base==0xec4c:
            assert [op(sub),op(sub+2)]==[('movw','r14, r24'),('movw','r16, r26')]
            sub,reg = sub+4,14
            assert [op(sub+8),op(sub+10)]==[('movw','r22, r16'),('movw','r20, r14')]
        assert [op(sub+i*2) for i in range(4)]==[
            ('sbc' if i else 'sub',f'r{reg+i}, r{src+i}') for i in range(4)]
        if sub+8!=test:
            assert not any('r2' in op(p)[1] for p in range(sub+8,test-8,2) if base==0x2d870)
            assert [op(test-8+i*2) for i in range(4)]==[
                ('cpc' if i else 'cp',f'r{20+i}, r1') for i in range(4)]
        assert op(test)[0]=='brne'
        pcs = [*range(base,base+32,4),*range(base+32,test+2,2)]
        for p,q in zip(pcs,pcs[1:]):
            assert preds(q)=={p}
    path = fgwait.restricted(h,17,gates)
    assert not stores(op,path,Z) and set(expected).isdisjoint(path)
    assert {0xec24,0xec26,0xebec}<=path
    for p,site in zip(gates,expected,strict=True):
        assert site in fgwait.restricted(h,17,{k:v for k,v in gates.items() if k!=p})
    # The other entrances to ecda are *after* the queue test. Keep
    # the old 522-cycle bound from solo_tx_cmp_wait for that side.
    cut = nx.subgraph_view(h,filter_node=lambda u:u[0]!=0xebec,
                           filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    start, = (u for u in cut if u[0]==0xec24)
    assert 0xecda not in {u[0] for u in nx.descendants(cut,start)}


def disable(op,graph):
    _,g,r,c = graph
    assert r[0xa70c]=={0x7ece,0x24c4e,0x25742}
    chain(r,0xa70c,0xa70e,0xa710,0xa712)
    # Both bypasses require a rejection by mayDisableMotors. Neither
    # bypass calls anything before the final test. An IRQ can only set
    # terminal to 1 or 2, both rejected, so neither reaches 7ece.
    chain(r,0x7d7c,0x7d7e,0x7d82,0x7d84,0x7d86)
    chain(r,0x7dc8,0x7dcc,0x7dce,0x7dd0,0x7f1a,0x7f1c)
    assert r[0x7eb6]=={0x7eb2,0x7f1c,0x7d86}
    chain(r,0x7eae,0x7eb2)
    chain(r,0x7eb6,0x7eb8,0x7ebc,0x7ebe,0x7ec0,0x7ec4,0x7ec6,0x7eca,0x7ecc,0x7ece)
    chain(r,0x7d84,*range(0x7d88,0x7db9,4))
    assert 0x7eae not in heatwait.local(g|{0x7db8:set()},[0x7b70])
    assert 0x7eae in heatwait.local(g,[0x7db8])
    tail = fault.ticket.reachable(graph,0x7db8,{0xa70c})
    assert stores(op,tail,Z)==set(range(0xd888,0xd898,4))
    assert all(op(p)[1].endswith(', r1') for p in stores(op,tail,Z))
    chain(r,0x169d8,0x169da,0x169dc,0x169de,0x169e2)
    chain(r,0x1ebfc,*range(0x1ec00,0x1ec1e,2))
    assert all(op(p)[0]=='std' for p in range(0x1ec04,0x1ec1a,2))
    assert 0xa6a+49==0xa9b
    clean = fault.ticket.reachable(graph,0x7eae,{0xa70c})
    assert not stores(op,clean,{0xa6a,0xa9b})
    assert 0x14eb4 not in clean


def scan_anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    for p in (0x24c3a,0x256ec):
        assert [op(q) for q in (p-4,p-2,p,p+4)]==[
            ('ldi','r24, 0x01'),('ldi','r25, 0x00'),('call','0x9f90'),('and','r24, r24')]
    assert [op(p) for p in (0x24c40,0x256f2,0x9fc0,0x9ff6,0x9ff8,0x9ffa,0x9ffc,
                             0xa03e,0xa042,0xa046,0xa04a)]==[
        ('breq','.+46'),('brne','.+2'),('movw','r14, r24'),('ldi','r24, 0x01'),
        ('cp','r14, r24'),('cpc','r15, r1'),('breq','.+4'),('lds','r24, 0x0856'),
        ('cpse','r24, r1'),('call','0x2eeb0'),('mov','r17, r24')]
    assert [op(p) for p in (0x2eeb4,0x2eeb6,0x2eeb8,0x2eebc,0x2eec0,0x2eee2,
                             0x2eee4,0x2eee6,0x2eee8)]==[
        ('ldi','r25, 0x00'),('ldi','r24, 0x00'),('call','0x2ee78'),('lds','r28, 0x0a35'),
        ('lds','r29, 0x0a36'),('ldi','r24, 0x01'),('or','r28, r29'),('breq','.+2'),
        ('ldi','r24, 0x00')]
    assert [op(p) for p in (0x2ee78,0x2ee7c,0x2ee80,0x2ee82,0x2ee84,0x2ee86,0x2ee88,
                             0x2ee8c,0xed02,0xed04,0xda18,0xda1c,0xda20,0xda22)]==[
        ('lds','r18, 0x0a37'),('lds','r19, 0x0a38'),('movw','r20, r24'),('sub','r20, r18'),
        ('sbc','r21, r19'),('breq','.+38'),('sts','0x0a38, r25'),('sts','0x0a37, r24'),
        ('or','r24, r25'),('breq','.-44'),('lds','r24, 0x0a35'),('lds','r25, 0x0a36'),
        ('sbiw','r24, 0x00'),('brne','.+2')]
    assert [op(p) for p in (0x1ec88,0x1ec8a,0x1ec92,0x1ec94,0x1ec96,0x1ec98,
                             0x1ec9a,0x1ec9c,0x1eca0,0x1eca4,0x1ec6c,0x1ec6e)]==[
        ('ldi','r30, 0x35'),('ldi','r31, 0x0a'),('ld','r28, z'),('ldd','r29, z+1'),
        ('std','z+1, r1'),('st','z, r1'),('std','z+3, r1'),('std','z+2, r1'),
        ('call','0x1ec1e'),('movw','r24, r28'),('andi','r18, 0xfd'),('sts','0x006e, r18')]


def scan(ins,code,graph):
    op = partial(fault.dms.axes.op,ins)
    _,g,r,c = graph
    # Successful wait consumes the last successful queue observation,
    # including across nested calls to the foreground pump.
    heatwait.anchors(ins)
    heatwait.wait(ins,code,graph)
    for start,end,entry,n in ((0x24c3a,0x24c4e,0x24c42,4),(0x256ec,0x25742,0x256f6,19)):
        chain(r,start-4,start-2,start,start+4,start+6,entry)
        assert c[end]==0xa70c
        seen,todo = set(),[end]
        while todo:
            p = todo.pop()
            if p==start+6 or p in seen:
                continue
            assert len(seen)<n and r[p]
            seen.add(p)
            todo.extend(r[p])
        assert len(seen)==n and seen & g[start+6]=={entry}
        assert {c[p] for p in (seen-{end}) & c.keys()}<= {0x318bc,0xa57c,0x7434}
    # AllOutputs rules out the other success LDI at 9ffe. The only
    # possible nonzero return is therefore r17 from drain at a04a.
    assert all(origins(code,graph,0x9ff8,i)=={0x9fc0} for i in (14,15))
    assert not any('r24' in op(p)[1] or 'r25' in op(p)[1]
                   for p in range(0x9f90,0x9fc0,2) if p in ins and p not in (0x9fa8,0x9faa))
    assert r[0x9ffe]=={0x9ffc} and g[0x9ffc]=={0x9ffe,0xa002}
    chain(r,0xa03e,0xa042,0xa046,0xa04a)
    # No returning success through CLI until the snapshot and the
    # zero test in drain. setLeadSteps(0) leaves lead zero whether
    # or not a balance change and a timer activation were necessary.
    chain(r,0x2eeb0,0x2eeb2,0x2eeb4,0x2eeb6,0x2eeb8,0x2eebc,0x2eec0)
    chain(r,0x2ee78,0x2ee7c,0x2ee80,0x2ee82,0x2ee84,0x2ee86,0x2ee88,0x2ee8c)
    assert g[0x2ee86]=={0x2ee88,0x2eeae}
    assert g[0x2eee6]=={0x2eee8,0x2eeea}
    assert [op(p) for p in (0x2eeea,0x2eeec,0x2eeee)]==[
        ('pop','r29'),('pop','r28'),('ret','')]
    drain = fault.ticket.reachable(graph,0x2eeb0,set())
    assert stores(op,drain,E)=={0x2ee88,0x2ee8c,0x2ee9c,0x2eea0}
    assert not {p for p in drain if op(p)[0] in ('sei','st','std') or
                (op(p)[0]=='out' and op(p)[1].startswith('0x3f,'))}
    assert {p for p in drain if any(x in op(p)[1] for x in ('r28','r29'))}=={
        0x2eeb0,0x2eeb2,0x2eebc,0x2eec0,0x2eec6,0x2eed0,0x2eedc,0x2eee4,0x2eeea,0x2eeec}
    # No queue or direct publication and no E debt after the final
    # test. stopDirectMove is inert at zero, inhibit clears both words.
    tail = fault.ticket.reachable(graph,0xa04a,{0xa038})
    for start in (0x318bc,0xa57c,0x7434):
        tail.update(fault.ticket.reachable(graph,start,set()))
    assert stores(op,tail,E|MOTION)=={0x2223a,0x2362e,0x27406,0x27412,0x27416}
    assert all(op(p)[1].endswith(', r1') for p in stores(op,tail,MOTION)-{0x2223a})
    assert not {0x2ee78,0x2ee72,0x17076,0xa70c}&tail
    assert {0x1ec96,0x1ec98,0x1ec9a,0x1ec9c}<=tail
    chain(r,0x1ec84,*range(0x1ec86,0x1eca2,2),0x1eca4,0x1eca6,0x1eca8,0x1ecaa)
    assert not any('r28' in op(p)[1] or 'r29' in op(p)[1]
                   for p in fault.ticket.reachable(graph,0x1ec1e,set()))
    assert 0x1ec82 not in heatwait.local(g|{0x1ec6e:set()},[0x1ec1e])


def scan_irq(op,code,h):
    gates = {0xe888:0xe88a,0x313d8:0x313dc,0x313e0:0x313e4}
    assert [op(0xecfa),op(0xecfe)]==[('lds','r24, 0x0a37'),('lds','r25, 0x0a38')]
    before = fgwait.restricted(h,17,gates)
    assert 0x2ee72 in before
    for p,q in ((0xecfa,0xecfe),(0xecfe,0xed02),(0xed02,0xed04)):
        assert {v[0] for u in h if u[0]==q for v in h.pred[u]}=={p}
    quiet = fgwait.restricted(h,17,gates|{0xed04:0xecda})
    assert 0x2ee72 not in quiet and not stores(op,quiet,E)
    private = E|Z|{0xa6a,0xa9b,0xaa2}
    indirect = {k for k,s in fgwait.inhibit.objects.expected().items() if private & s}
    assert indirect=={0xda46,0xda48,0x1ec96,0x1ec98,0x1ec9a,0x1ec9c}
    assert not indirect & quiet
    assert stores(op,{u[0] for u in h},{0xa6a,0xa9b,0xaa2})=={0x246e6,0x246f2,0x1a112}
    for v in raw.VECTORS:
        if v==17:
            continue
        edges = {}
        path = raw.audit(code,v,edges=edges)[1]
        assert not stores(op,path,private)
        if v==21:
            assert indirect & path=={0xda46,0xda48}
            path = fgwait.restricted(edges,21,{0xda22:0xda24})
        assert not indirect & path


def costs(ins,irq,g,c):
    from pwm_sample_state import edge_cycles
    import solo_tx_balance_cut
    op = partial(fault.dms.axes.op,ins)
    cost = irq['cost']
    step = partial(edge_cycles,ins,cost,irq['target'])

    def price(gates,start=0xa710,end=0xa742):
        @cache
        def walk(p):
            if p==end or not g[p]:
                assert p==end or op(p)[0]=='ret'
                return cost(ins[p][1])
            extra = walk(c[p]) if p in c else 0
            return extra+max(step((p,),(q,))+walk(q) for q in g[p] if q==gates.get(p,q))
        return walk(start)

    # Count the clear and its delayed successor. No sensor discount.
    assert price({})==214
    assert price({0x16aee:0x16af0,0x16af6:0x16b28})==191
    assert price({0x16ae6:0x16b28})==183

    # A rejected scan disable returns to reset(), where each of the
    # next stores has its own opening. Even all seven cost <61.
    assert g[0xa718]=={0xa71a,0xa71c}
    assert g[0xa71a]=={0xa7b2} and g[0xa7b4]=={0xa7ae}
    assert g[0xa7ae]=={0xa7b0}
    assert all(op(p)==('sts','0x0713, r1') and op(p+4)==('call','0x1eb22')
               for p in (0x24c52,0x25746))
    assert [op(p) for p in (0x1eb22,0x1eb26)]==[('sts','0x0a33, r1'),('sts','0x0a2c, r1')]
    assert price({0xa718:0xa71a},end=0xa7b0)+cost('sts')*3+cost('call')<61

    # At zero balance there is no pulse. Cross-check the old expiry
    # rule, including the no-skip at d934 once d8fe has been taken.
    from contextlib import redirect_stdout
    with redirect_stdout(None):
        assert solo_tx_balance_cut.cap(ins,irq)==(188,164)
    # The previous 164 includes ten clocks for dispatch. Use the same
    # five plus three as joint.timer.
    return dict(disableCLI=191,scanCLI=183,scanA=162,scanReject=61)


def retire(op,ins,irq,h):
    """Reuse the zero correction at the other two queue returns."""
    from pwm_sample_state import edge_cycles
    step = partial(edge_cycles,ins,irq['cost'],irq['target'])
    moving = fault.dms.axes.adc.MOVING
    assert moving[0xebf0]==0xebf2
    assert [op(0xebec),op(0xebf0)]==[('lds','r24, 0x168f'),('cpse','r24, r1')]
    view = nx.subgraph_view(h,filter_edge=lambda u,v:moving.get(u[0],v[0])==v[0])
    start = raw.VECTORS[17],()
    origins = {u for u in nx.descendants(view,start) if u[0] in (0x31464,0x28454)}
    assert len(origins)==8
    # Neither scan caller can have observed the nonempty queue.
    empty = nx.subgraph_view(view,filter_node=lambda u:u[0]!=0xebec)
    assert not origins & nx.descendants(empty,start)
    assert [op(0x30f66+i*4) for i in range(8)]==[
        ('lds',f'r{i+20}, 0x{0x46a+(i+4)%8:04x}') for i in range(8)]
    assert [op(0x30f86+2*i) for i in range(4)]==[
        ('cpc' if i else 'cp',f'r{20+i}, r{24+i}') for i in range(4)]
    assert op(0x30f8e)==('brne','.+32')
    assert op(0x31464)==('call','0x28454') and op(0x28454)==('cli','')
    assert [op(p) for p in (0x2d1ac,0x2d1ae,0x2d1b0)]==[
        ('sei',''),('movw','r24, r14'),('call','0x2c7cc')]
    # This SEI adds an admission before CALL. That continuation cannot
    # be among the zero-admission RETIs retained at 28454.
    @cache
    def walk(u):
        if op(u[0])[0]=='sei':
            assert u[0]==0x2d1ac
            return None
        if not h[u]:
            assert op(u[0])[0]=='reti'
            return irq['cost']('reti')
        return max((step(u,v)+t for v in h[u] if (u[0]!=0x30f8e or v[0]==0x30f90)
                    and (t:=walk(v)) is not None),default=None)
    totals = {}
    for u in origins:
        if (t:=walk(u)) is not None:
            totals[u[0]] = max(totals.get(u[0],0),t)
    assert totals=={pc:t for (pc,_),(_,t) in RETIRE.items()}
    return {hex(k):v for k,v in totals.items()}


def check_graph(archive,code,ins,irq,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x7d98:'0x046a, r28',0x7da8:'0x046d, r1',
        0x7eae:'0x7a4c',0x7ebe:'.+2',0x1ec06:'z+48, r1',0x16aec:'r18, 0x02',
        0x16af0:'r18, 0x0a9c',0xa73a:'0x16ae6',0x1a110:'r24, 0x0a'})
    scan_anchors(ins)
    fault.reject_changes(scan_anchors,ins,{0x24c36:'r24, 0x00',0x256e8:'r24, 0x00',
        0x9ff8:'r12, r24',0xa042:'r24, r2',0x2eeb6:'r24, 0x01',0x2eee4:'r28, r28',
        0x2ee86:'.+2',0xed02:'r24, r24',0xda1c:'r25, 0x0a35',0x1ec6c:'r18, 0xff'})
    op = partial(fault.dms.axes.op,ins)
    graph = None,g,r,c
    idle = fgwait.idle_irq(archive,ins,code)
    edges = {}
    raw.audit(code,17,edges=edges)
    h = nx.DiGraph(edges)
    zero_z(op,h)
    disable(op,graph)
    scan(ins,code,graph)
    scan_irq(op,code,h)
    fgwait_scan.mode(ins,code,graph)
    wait = fgwait_scan.price(op,ins,irq,h)
    return dict(conditional=True,releaseProof=False,scanWait=wait,**idle,
                retire=retire(op,ins,irq,h),**costs(ins,irq,g,c))


def check(archive,root):
    build = fault.builds.inspect(archive)
    assert any(line.startswith(b'00800907 00000016 B ') and b'heatBedScan' in line
               for line in build.symbols.splitlines())
    code = build.flash[:build.text_size]
    with patch.object(fault,'check_graph',partial(check_graph,archive,code)):
        return fault.prepare(archive,root)


class Proof(timer_retire.Proof):
    def timelines(self,case,key,split):
        if key not in PAIRS:
            yield from super().timelines(case,key,split)
            return
        pc,p = key
        if key in RETIRE:
            j,cap = RETIRE[key]
            assert case[10][pc].keys()=={j}
            tails = case[10]|{pc:{j:min(cap,case[10][pc][j])}}
            yield from super().timelines((*case[:10],tails,*case[11:]),key,split)
            return
        j = int(pc==0xec24)
        prefix = SITES[p]
        assert p not in case[5] and case[10][pc].keys()=={j}
        assert tuple(case[4][p][:len(prefix)])==prefix
        # The existing wait transition may subtract up to five cycles after
        # T1 re-entry. Keep all five extra on both shorter branches.
        for cli,old,cap in ((191,522+5,231),(183,608+5,162),(61,None,231)):
            bound = 61 if cli==61 else sum(prefix)+cli
            row = tuple(min(x,bound) if i==len(prefix) or cli==61 else x
                        for i,x in enumerate(case[4][p]))
            tails = case[10]
            if old is not None:
                tails = tails|{pc:{j:min(old+j,tails[pc][j])}}
            branch = (*case[:4],case[4]|{p:row},*case[5:10],tails,*case[11:])
            for prices,times,when,slots,a,o in super().timelines(branch,key,split):
                yield prices,times,when,slots,min(a,cap),o


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(json.dumps(check(archive,root),sort_keys=True))
