"""X44 #2995, the three foreground callers of latchMotionFault.

Use after solo_tx_fg_state and the reviewed writer and register checks.
A zero E interval is handled directly, without invoking the I=36 prices
or the autonomous spacing lemma to exclude an E service.
"""
from functools import partial, reduce
from operator import or_

import solo_auto_heat as heat
import solo_auto_ticket as ticket
import solo_irq_preserve as raw
import solo_tx_fg_state as state
from solo_auto_uart import dms,reject_changes

SITES = {0x246cc,0x246ce,0x246d0}


def anchors(ins):
    op = partial(dms.axes.op,ins)
    assert [op(p) for p in (0x246cc,0x246ce,0x246d0)]==[
        ('push','r28'),('in','r28, 0x3f'),('cli','')]
    assert [op(p) for p in (0x1c82e,0x1c832,0x1c834,0x1c85e,0x1c9d8,0x1c9da,
            0x1c9de,0x1c9e0,0x1c9fa)]==[
        ('lds','r24, 0x0a6a'),('cpi','r24, 0x05'),('brne','.+52'),('call','0x27952'),
        ('ldi','r24, 0x03'),('call','0x13ab6'),('and','r24, r24'),('breq','.+36'),
        ('call','0x27952')]
    assert [op(p) for p in (0x13ab6,0x13ab8,0x13aba,0x13abc,0x13ac0,0x13ae4,
            0x13ae8,0x13aea,0x13aec,0x13b08,0x13b00,0x13b02,0x13b04,0x13b06)]==[
        ('push','r28'),('push','r29'),('mov','r29, r24'),('lds','r24, 0x0a6a'),
        ('cpse','r24, r29'),('call','0x2ed92'),('and','r24, r24'),('breq','.+28'),
        ('ldi','r24, 0x00'),('sts','0x0a43, r1'),('out','0x3f, r28'),
        ('pop','r29'),('pop','r28'),('ret','')]
    for j in range(4):
        assert op(0xa95c+4*j)==('lds',f'r{24+j}, 0x{0xa3a+j:04x}')
        assert op(0xa96c+2*j)==('cpc' if j else 'cp',f'r{12+j}, r{24+j}')
        assert op(0xa976+4*j)==('sts',f'0x{0xa3a+j:04x}, r{12+j}')
        assert op(0xa99e+2*j)==('cpc' if j else 'cp',f'r{12+j}, r1')
        assert op(0x2edbc+4*j)==('lds',f'r{20+j}, 0x{0xa3a+j:04x}')
    assert [op(p) for p in (0xa958,0xa95a,0xa974,0xa986,0xa998,0xa99c,0xa9a6,0xa9c8)]==[
        ('in','r28, 0x3f'),('cli',''),('breq','.+38'),('call','0x1ec1e'),
        ('call','0x2edac'),('out','0x3f, r28'),('brne','.+82'),('call','0x246cc')]
    assert [op(p) for p in (0x2edcc,0x2edce,0x2edd0,0x2edd2,0x2edd4,0x2ee70,
            0x2ee72,0x2ee76)]==[
        ('or','r20, r21'),('or','r20, r22'),('or','r20, r23'),('brne','.+2'),
        ('rjmp','.+160'),('ori','r19, 0x02'),('sts','0x006e, r19'),('ret','')]
    for p,r in ((0xd9de,18),(0xdaf8,24),(0x1ec6e,18),(0x3613c,24),(0x3614e,24)):
        assert op(p-6)==('lds',f'r{r}, 0x006e')
        assert op(p-2)==(('ori','r24, 0x04') if p==0x3614e else ('andi',f'r{r}, 0xfd'))
        assert op(p)==('sts',f'0x006e, r{r}')
    assert op(0x359e0)==op(0x36e82)==('sts','0x006e, r1')
    assert op(0x35a0e)==('ldi','r24, 0x01') and op(0x35aa8)==('sts','0x006e, r24')
    assert op(0x36144)==('cli','')


def pause(ins,g,r,c):
    op = partial(dms.axes.op,ins)
    graph = (None,g,r,c)
    assert r[0x246cc]=={0x1c866,0x1ca02,0xa9c8}
    assert all(c[p]==0x246cc for p in r[0x246cc])
    assert r[0x246ce]=={0x246cc} and r[0x246d0]=={0x246ce}

    def backwards(p,stop):
        seen,todo = set(),[p]
        while todo:
            q = todo.pop()
            if q==stop or q in seen:
                continue
            assert r[q] and len(seen)<100
            seen.add(q)
            todo.extend(r[q])
        return seen

    # Last successful finishExtrusion(3) iteration. Both mismatch
    # returns via 13ae4 produce zero, even when stopBraking is false.
    assert g[0x13ac0]=={0x13ac2,0x13ac4} and g[0x13ac2]=={0x13ae4}
    assert g[0x13aea]=={0x13aec,0x13b08} and g[0x13aee]==g[0x13b0c]=={0x13b02}
    assert r[0x13b02]=={0x13aee,0x13b00,0x13b0c}
    assert r[0x13b08]=={0x13aea} and r[0x13aee]=={0x13aec} and r[0x13b0c]=={0x13b08}
    assert g[0x13ae4]=={0x13ae8} and g[0x13ae8]=={0x13aea}
    assert not g[0x13b06] and r[0x13b06]=={0x13b04} and r[0x13b04]=={0x13b02}
    assert r[0x13abc]=={0x13aba,0x13ae2} and g[0x13ae2]=={0x13abc}
    assert not any('r29' in op(p)[1] for p in g if 0x13ac2<=p<0x13b00)
    success=backwards(0x13b00,0x13abc)
    assert 0x13ac0 in success and success & c.keys()=={0x13af8}
    assert c[0x13af8]==0x2eeb0 and g[0x1c9e0]=={0x1c9e2,0x1ca06}
    # Parking may call deriveParkingSteps repeatedly. All indirect
    # stores here address the local result supplied in r19:r18.
    park=backwards(0x1c866,0x1c82e)
    retract=backwards(0x1ca02,0x1c9d8)
    assert {0x1c832,0x1c834}<=park and g[0x1c834]=={0x1c836,0x1c86a}
    assert {0x1c9da,0x1c9e0}<=retract
    assert (park|retract) & c.keys()=={0x1c85e,0x1c866,0x1c9da,0x1c9fa,0x1ca02}
    pcs = (park | retract | success | ticket.reachable(graph,0x27952,set())
           | ticket.reachable(graph,0x2eeb0,set()))
    assert not any(op(p)[0]=='sts' and op(p)[1].startswith('0x0a6a,') for p in pcs)
    assert {p for p in pcs if ins[p][1] in ('st','std')}=={
        0x27a00,0x27a02,0x27a04,0x27a06,0x27a5c,0x27a5e,0x27a60,0x27a62}
    assert [op(p) for p in (0x1c846,0x1c848,0x1c84a,0x1c85a,0x1c9f2,0x279fe,0x27a5a)]==[
        ('movw','r24, r28'),('adiw','r24, 0x01'),('movw','r14, r24'),
        ('movw','r18, r14'),('movw','r18, r28'),('movw','r30, r16'),('movw','r30, r16')]


    assert op(0x279ca)==('movw','r16, r18')
    assert op(0x1c9f4)==('subi','r18, 0xff') and op(0x1c9f6)==('sbci','r19, 0xff')
    assert r[0x13aba]=={0x13ab8} and r[0x13ab8]=={0x13ab6}
    assert [op(p) for p in (0x1c890,0x1c892,0x1c894,0x1c896,0x1c898,0x1c89a)]==[
        ('subi','r17, 0xff'),('ldi','r31, 0x04'),('add','r14, r31'),
        ('adc','r15, r1'),('cpi','r17, 0x03'),('brne','.-78')]


def clock(ins,g,r,c,code):
    import solo_irq_objects as objects
    op = partial(dms.axes.op,ins)
    # Collect incoming edges across all vector contexts, including
    # foreground code shared with Timer1. Keep the existing assumption
    # about valid foreground objects and the exclusive timer owners.
    guard = {0x6e,0xa6a,*range(0xa3a,0xa3e)}
    incoming = {}
    for v in raw.VECTORS:
        edge = {}
        pcs = raw.audit(code,v,edges=edge)[1]
        assert all(not guard & targets for targets in objects.walk(code,v).values())
        for (src,_),dests in edge.items():
            for dst,_ in dests:
                incoming.setdefault(dst,set()).add(src)
        stores={p for p in pcs if ins[p][1]=='sts' and raw.word(code,p+2) in guard}
        assert stores=={17:{0x1a112,0x1ec6e,0x2ee72},21:{0xd9de,0xdaf8}}.get(v,set())

    # Cold TIMSK0 writes clear OCIE0A or set only other bits. The
    # remaining modifier at 3614e reads and writes within a CLI.
    stores={p for p in ins if ins[p][1]=='sts' and raw.word(code,p+2) in guard-{0xa6a}}
    assert stores=={0xa976,0xa97a,0xa97e,0xa982,0xd9de,0xdaf8,0x1ec6e,0x2ee72,
                    0x359e0,0x35aa8,0x3613c,0x3614e,0x36e82}
    assert all(op(p)[0] in ('sts','ldi','out') and not op(p)[1].startswith('r24,')
               for p in g if 0x35a0e<p<0x35aa8)
    def before(p):
        return r.get(p,set()) | incoming.get(p,set())
    for lo,hi in ((0x35a0e,0x35aac),(0x36144,0x36152),(0xa958,0xa9cc),
                  (0x2edac,0x2ee78),(0x1ec1e,0x1ec84)):
        assert all(lo<=q<hi for p in range(lo+2,hi,2) for q in before(p))
    for p in (0xd9de,0xdaf8,0x1ec6e,0x3613c,0x3614e):
        assert before(p)=={p-2} and before(p-2)=={p-6}

    # The only interval update (a976) is masked through resetClock.
    # On equality the BREQ reuses the already published interval.
    # Both cases compare the same r12:r15 with zero after OUT.
    assert g[0xa974]=={0xa976,0xa99c} and g[0xa9a6]=={0xa9a8,0xa9fa}
    assert all(g[p]=={p+ins[p][0]} for p in g if 0xa9a8<=p<0xa9c8)
    assert all(op(p)==('sts',f'0x{a:04x}, r1') for p,a in
               zip(range(0xa9a8,0xa9c8,4),(*range(0x70b,0x70f),*range(0x317,0x31b)),strict=True))
    assert {p for p in c if 0xa95a<p<0xa9c8}=={0xa986,0xa998}
    for lo,hi in ((0x1ec1e,0x1ec84),(0x2edac,0x2ee78)):
        assert not any(p in c or op(p)[0] in ('sei','st','std') or
                       op(p)[1].split(',')[0] in ('r12','r13','r14','r15')
                       for p in g if lo<=p<hi)
    # All reset paths pass the OCIE0A clear. The sole arm site
    # requires a nonzero OR over all four interval bytes.
    graph=(None,g,r,c)
    assert 0x1ec82 not in ticket.reachable(graph,0x1ec1e,{0x1ec6e})
    assert before(0x2edd6)=={0x2edd2} and before(0x2edd4)=={0x2edd2}
    assert g[0x2edd2]=={0x2edd4,0x2edd6} and g[0x2edd4]=={0x2ee76}
    assert 0x2ee72 not in ticket.reachable(graph,0x2edac,{0x2edd6})
    assert 0x2ee72 in ticket.reachable(graph,0x2edac,set())
    assert all(before(p+ins[p][0])=={p} for p in range(0x2edbc,0x2edd2,2) if p in g)


class Proof:
    def refine(self,case):
        out=dict(case[3])
        # Only the returning histories in state.CHECKED require a
        # previous zero pause. Seven earlier positions before RETI
        # have already been checked without this restriction.
        late=(*case[:2],heat.frontier.LIMIT,*case[3:])
        for key in case[3]:
            pc,p=key
            if pc not in state.CHECKED or p not in SITES:
                continue
            # Keep full foreground times even at 246cc, before both
            # PUSH and IN. Use the existing Timer1 cost model unchanged.
            bounds=heat.rectangles(late,key,{},verify=True)
            out[key] &= reduce(or_,bounds.values(),0)
            if not out[key]:
                del out[key]
        return out


def check_graph(ins,irq,g,r,c,code):
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert not {0xe7f4,0xe7f6} & state.CHECKED
    assert heat.frontier.LIMIT==2531
    for p,q in ((0x1c834,0x1c86a),(0x1c9e0,0x1ca06),(0x13aea,0x13b08),
                (0xa974,0xa99c),(0xa9a6,0xa9fa),(0x2edd2,0x2edd6),(0x2edd4,0x2ee76)):
        assert irq['target'](ins[p][2])==q
    anchors(ins)
    reject_changes(anchors,ins,{0x1c832:'r24, 0x00',0x1c9d8:'r24, 0x00',0x13ac0:'r24, r1',
        0x13aec:'r24, 0x01',0xa974:'.+36',0xa982:'0x0a3d, r14',0xa9a4:'r15, r2',
        0x35a0e:'r24, 0x03',0x3614c:'r24, 0x06',0x2edd0:'r20, r22',0x2edd4:'.+156'})
    pause(ins,g,r,c)
    clock(ins,g,r,c,code)
    return Proof()

