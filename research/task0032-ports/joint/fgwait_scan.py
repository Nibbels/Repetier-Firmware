"""X44 #2995, compensation is off at both scan motor handovers."""
from functools import cache, partial

import solo_auto_scanxz as scanxz
from joint import fgwait,heatwait

fault,raw = fgwait.fault,fgwait.inhibit.irq


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0x15698,0x156a8,0x156aa,0xd884,0x1eba2,0x1eba4,0x1eba6,
                            0x24572,0x24576,0x24578,0x24588,0x2458a,0x247de,0x247e2,
                            0x247e4,0x247f8)]==[
        ('call','0xd850'),('ldi','r24, 0x01'),('sts','0x0907, r24'),('sts','0x0488, r1'),
        ('ldi','r28, 0x07'),('ldi','r29, 0x09'),('st','y, r1'),('lds','r24, 0x0907'),
        ('cpse','r24, r1'),('rjmp','.+14'),('ldi','r24, 0x01'),('ret',''),
        ('call','0x24572'),('cpse','r24, r1'),('rjmp','.+22'),('sts','0x0488, r24')]
    assert [op(p) for p in (0x321e8,0x321ec,0x321ee,0x3221a,0x3221c,0x32222,
                            0x32226,0x24546,0x2454a,0x2454c,0x25706,0x25714,0x25730,
                            0xa58a,0x1fed0)]==[
        ('lds','r25, 0x0920'),('cpse','r25, r1'),('rjmp','.+86'),('ldi','r24, 0x01'),
        ('sts','0x0920, r24'),('call','0x24802'),('sts','0x0920, r1'),
        ('lds','r24, 0x0920'),('cpse','r24, r1'),('rjmp','.+28'),('ldi','r24, 0x00'),
        ('cpse','r24, r1'),('call','0xa57c'),('call','0x1fed0'),('call','0xd850')]
    assert [op(p) for p in (0x24b62,*range(0x24b66,0x24b7a,2))]==[
        ('lds','r30, 0x0907'),('subi','r30, 0x01'),('cpi','r30, 0x15'),('brcs','.+2'),
        ('rjmp','.+258'),('ldi','r31, 0x00'),('eor','r24, r24'),('subi','r30, 0x42'),
        ('sbci','r31, 0xda'),('sbci','r24, 0xfe'),('jmp','0x3c2fa')]


def mode(ins,code,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x156a8:'r24, 0x02',0xd884:'0x0488, r24',
        0x1eba6:'y, r24',0x24572:'r24, 0x0908',0x247e2:'r24, r2',0x321e8:'r25, 0x0921',
        0x2454a:'r24, r2',0x25706:'r24, 0x01',0xa58a:'0x1fed4',0x24b66:'r30, 0x02'})

    def chain(*pcs):
        for p,q in zip(pcs,pcs[1:]):
            assert r[q]=={p}
    def writes(addr):
        return {p for p in ins if op(p)[0]=='sts' and op(p)[1].startswith(f'0x{addr:04x},')}

    # The first switch arm is reachable only from phase one. Verify
    # both jump tables, including the stubs outside the function.
    tables = {p:[2*raw.word(code,p+4+2*i) for i in range(n)]
              for p,n in ((0x24b78,21),(0x256cc,10))}
    scanxz.dispatch(code,(tables,g,r,c))
    assert 2*(-0xfeda42 & 0xffffff)==0x24b7c
    assert tables[0x24b78][0]==0x27a and tables[0x24b78].count(0x27a)==1
    chain(0x24b62,0x24b66,0x24b68,0x24b6a,*range(0x24b6e,0x24b7a,2),0x27a,0x24c32)

    # In the regular foreground the BSS phase starts at zero. Its
    # private indirect reset also writes zero. Every publication of
    # one must therefore have called disableCMPnow immediately before.
    phases = writes(0x907)
    assert phases=={0x156aa,0x1c084,0x1c098,0x1c17a,0x24a78,0x24b5e,
                    0x24c6c,0x24d12,0x24fe2,0x2502e}
    for p in phases-{0x156aa}:
        assert op(p)==('sts','0x0907, r24')
        for q in r[p]:
            if op(q)[0]=='rjmp':
                q, = r[q]
            assert op(q)[0]=='ldi' and op(q)[1].startswith('r24, ')
            assert int(op(q)[1].split(', ')[1],16)>1
    chain(0x15698,0x1569c,0x156a0,0x156a4,0x156a8,0x156aa)
    assert writes(0x488)=={0xd884,0x247f8}
    assert 0xd8ac not in heatwait.local(g|{0xd884:set()},[0xd850])
    assert {p for p in heatwait.local(g,[0xd850]) if not g[p]}=={0xd8ac}
    # While the heat-bed phase is nonzero, isAnyScanRunning returns
    # one. The sole enabling store requires a zero return.
    chain(0x247de,0x247e2,0x247e6,0x247ea,0x247ee,0x247f2,0x247f6,0x247f8)
    assert g[0x24578]=={0x24588} and g[0x247e4]=={0x247fc}
    assert 0x247f8 not in heatwait.local(g,[0x247de],{0x247e2:0x247e4})

    # Nested dispatch returns immediately. Discard only sets a
    # deferred request. Allow any panel or diagnostic operation.
    assert writes(0x920)=={0x3221c,0x32226}
    chain(0x3221a,0x3221c,0x32220,0x32222)
    chain(0x321e8,0x321ec,0x321f0)
    chain(0x24546,0x2454a,0x2454e)
    def reach(start,block):
        return fault.ticket.reachable(graph,start,block)
    cut = {0x321f0,0x2454e}
    assert 0x32226 not in reach(0x24802,cut)
    wait = reach(0x9f90,cut)
    assert not {0x1eba6,0x32226,0x24802}&wait and wait & phases=={0x156aa}
    assert all(0x1eba6 in reach(0x9f90,{p}) for p in cut)
    assert 0x247f8 in wait and 0x247f8 not in reach(0x9f90,cut|{0x247e6})

    # The other successful scan must have reloaded the mesh. The
    # literal-zero bypass can never take the final nonzero edge.
    chain(0x25730,0x25734,0x25736,0x25738,0x2573c)
    assert r[0x25708]=={0x25706,0x2573c}
    chain(0x25708,0x2570c,0x2570e,0x25710,0x25714,0x25716,0x2573e,0x25742)
    assert not any('r24' in op(p)[1] for p in (0x25708,0x2570c,0x2570e,0x25710))
    assert c[0x25738]==0x7434 and c[0x2573e]==c[0x24c4a]==0x318bc
    assert all(0x247f8 not in reach(p,set()) for p in (0xa57c,0x7434,0x318bc))
    assert 0xd884 in reach(0xa57c,set())
    chain(*range(0xa57c,0xa58c,2))
    assert not any(s&{0x488,0x907,0x920} for s in fgwait.inhibit.objects.expected().values())


def price(op,ins,irq,h):
    """Cost the entire no-queue-test return with compensation disabled."""
    from pwm_sample_state import edge_cycles
    step = partial(edge_cycles,ins,irq['cost'],irq['target'])
    assert [op(p) for p in (0xec48,0xec88,0xec8a,0x30fb0,0x30fb4,0x30fb8,
                             0x30f0a,0x30f24,0x30f26)]==[
        ('lds','r18, 0x0488'),('and','r18, r18'),('breq','.+56'),('lds','r24, 0x168b'),
        ('lds','r25, 0x168c'),('call','0x30f0a'),('movw','r30, r24'),
        ('sbiw','r30, 0x00'),('breq','.+34')]
    assert [op(p) for p in range(0xecda,0xece8,2)]==[
        ('ldi','r19, 0xb8'),('mov','r12, r19'),('ldi','r19, 0x0b'),('mov','r13, r19'),
        ('mov','r14, r1'),('mov','r15, r1'),('rjmp','.-1254')]
    assert [op(p) for p in range(0xe80c,0xe818,2)]==[
        ('cp','r12, r1'),('ldi','r17, 0xff'),('cpc','r13, r17'),
        ('cpc','r14, r1'),('cpc','r15, r1'),('brcs','.+10')]
    assert 0x0bb8==3000<0xff00 and op(0xe804)==('call','0x30f4e')
    # As in solo_tx_cmp_wait, 3000 is not split. Current slot and
    # direct move remain zero. Both flag tests are over-approximated.
    def count(gates):
        @cache
        def walk(u):
            if u[0]==0xebec:
                return None
            if not h[u]:
                assert u[0]==0xe6a2 and op(u[0])[0]=='reti'
                return irq['cost']('reti')
            return max((step(u,v)+t for v in h[u] if v[0]==gates.get(u[0],v[0])
                        and (t:=walk(v)) is not None),default=None)
        return walk((0xec26,()))
    gates = {0x30f26:0x30f4a,0xe816:0xe822}
    assert count(gates)==635
    assert count(gates|{0xec8a:0xecc4})==608
    return 608
