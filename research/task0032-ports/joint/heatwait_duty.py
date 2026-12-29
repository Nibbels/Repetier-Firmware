"""X44 #2995, the participant lost by M116 has zero requested duty.

Apply within the occupied-queue argument of joint.heatwait and retain the
existing controller, indirect store, stack and IRQ ownership premises.
"""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait, faults

fault, objects = heatwait.fault, heatwait.objects
local, origins = heatwait.local, heatwait.origins
ARM, DUTY, PID = 0xe56a,0xe3de,0x2bf78
OFF = {0x2b04c:0x2b048,0x2b28c:0x2b288,0x2b876:0x2b874,0x2b908:0x2b902,
       0x2b9ac:0x2b9a6,0x2b9ba:0x2b9b4}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    for p,reg in ((0x2b21c,12),(0x2bef0,8)):
        assert [op(p+2*i) for i in range(7)]==[
            ('ldi','r18, 0x00'),('ldi','r19, 0x00'),('ldi','r20, 0x04'),('ldi','r21, 0x42'),
            ('movw',f'r24, r{reg+2}'),('movw',f'r22, r{reg}'),('call','0x3bfbc')]
        assert op(p+16)==('sbrs','r24, 7')
    assert [op(p) for p in (0x2b230,0x2b232,0x2aff6,0x2b04a,0x2b04c,0x2b064)]==[
        ('movw','r24, r28'),('call','0x2aff0'),('movw','r28, r24'),
        ('ld','r24, y'),('call','0xe3de'),('ret','')]
    assert [op(p) for p in (0x15be2,0x15be6,0x15c10,0x2bb9e,0x2bba0,0x2bba2,
                             0x2bba4,0x2bba6,0x2bba8,0x2c1cc,0x2bf72,0x2bf74,0x2bf76,PID)]==[
        ('lds','r24, 0x168f'),('cpse','r24, r1'),('call','0x38e14'),('movw','r26, r16'),
        ('adiw','r26, 0x0a'),('ld','r8, x+'),('ld','r9, x+'),('ld','r10, x+'),('ld','r11, x'),
        ('mov','r15, r22'),('mov','r22, r15'),('movw','r26, r16'),('ld','r24, x'),
        ('call','0xe3de')]
    assert all(op(p)==('mov','r15, r1') for p in (0x2bf1c,0x2bf44,0x2c266))
    assert all(op(p)==('ldi','r22, 0x00') for p in OFF.values())
    assert [op(p) for p in (0xe3fc,0xe3fe,0xe402,0xe404,0xe406,0xe40e,0xe4c6,0xe4c8,
                             0xe4ca,0xe4cc,0xe4ce,0xe4d0,0xe568,ARM,0xdc26,0xdc42,0xdc44,
                             0xdc76,0xdc78,0xdc7a,0xdc7c)]==[
        ('cpi','r24, 0x02'),('brcc','.+20'),('mov','r11, r22'),('mov','r17, r24'),
        ('cpse','r22, r1'),('call','0xdc1e'),('mov','r24, r17'),('ldi','r25, 0x00'),
        ('movw','r30, r24'),('subi','r30, 0x14'),('sbci','r31, 0xf8'),('movw','r12, r30'),
        ('movw','r26, r12'),('st','x, r11'),('mov','r29, r24'),('mov','r24, r29'),
        ('ldi','r25, 0x00'),('subi','r24, 0x14'),('sbci','r25, 0xf8'),
        ('movw','r30, r24'),('st','z, r1')]
    assert [op(p) for p in (0xbf8e,0xbf92,0x715c,0x7160,0x7162,0x7164,0x7168,
                             0x2b4fe,0x2b500,0x30cec)]==[
        ('call','0x7146'),('cpse','r24, r1'),('lds','r25, 0x06b9'),('andi','r25, 0x06'),
        ('ldi','r24, 0x01'),('brne','.+2'),('ret',''),('ori','r24, 0x04'),
        ('sts','0x06b9, r24'),('andi','r24, 0xfe')]


def chain(r,*pcs):
    for p,q in zip(pcs,pcs[1:]):
        assert r[q]=={p}


def region(graph,lo,hi):
    """Every path to hi passes lo within the same activation."""
    _,g,r,c = graph
    rows = local(r|{lo:set()},[hi])
    assert lo in rows and all(r[p] for p in rows) and not rows&set(c.values())
    return rows


def inhibit(ins,code,graph):
    # The M116 post-service test rejects flag0 bits 1 and 2. In particular
    # a thermal latch cannot clear targets and then resume an old PID grant.
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    chain(r,0xbf8a,0xbf8e,0xbf92,0xbf96,0xbf9a,0xbf9e,0xbfa0,0xbfa2,0xbfa6,0xbfaa,0xbfac)
    assert [op(p) for p in (0x7150,0x7152,0x7158,0x715a,0x7166)]==[
        ('ldi','r24, 0x01'),('ret',''),('and','r24, r24'),('breq','.-12'),('ldi','r24, 0x00')]
    path = local(g,[0x7146],{0x7164:0x7168})
    assert {p for p in path if not g[p]}=={0x7152,0x7168}
    assert r[0x7168]&path=={0x7164} and r[0x7152]=={0x7150}
    assert 0x7166 not in path
    def stores(rows):
        return {p for p in rows if op(p)[0]=='sts' and op(p)[1].startswith('0x06b9,')}
    assert stores(fault.ticket.reachable(graph,0x9df2,set()))=={0x7ec6,0xf094,0x22e98,0x2b500}
    assert not any(0x6b9 in s for s in objects.expected().values())
    for v in objects.irq.VECTORS:
        assert stores(objects.irq.audit(code,v)[1])==({0x30cee} if v==17 else set())
    for p in (0x7ec6,0xf094,0x22e98,0x2b500,0x30cee):
        assert op(p-6)==('lds','r24, 0x06b9') and op(p)==('sts','0x06b9, r24')
        assert op(p-2)[0]=='ori' or op(p-2)==('andi','r24, 0xfe')
        if p!=0x30cee:
            chain(r,p-6,p-2,p)
    assert op(0x2b4f8)==('cli','') and op(0x2b508)==('out','0x3f, r14')


def pid(ins,code,graph):
    _,g,r,c = graph
    # No autotune entry while the queue stays occupied.
    chain(r,0x15be2,0x15be6,0x15bea)
    assert g[0x15be6]=={0x15be8,0x15bea}
    body = fault.ticket.reachable(graph,0x9df2,{0x15bea})
    assert not {0x15c10,0x38e14}&body
    assert r[DUTY]&body==set(OFF)|{PID}
    assert ARM not in fault.ticket.reachable(graph,0x9df2,{DUTY})
    for p,z in OFF.items():
        assert c[p]==DUTY
        chain(r,*sorted(q for q in g if z<=q<=p))
        assert not any('r22' in fault.dms.axes.op(ins,q)[1] for q in g if z<q<p)
    # The only nonzero source is the PID calculation. It needs the
    # nonnegative compare result on exactly the target read at 2bba2.
    chain(r,0x2bf72,0x2bf74,0x2bf76,PID)
    assert origins(code,graph,0x2bf72,15)=={0x2c1cc,0x2bf1c,0x2bf44,0x2c266}
    calc = region(graph,0x2bf00,0x2c1cc)
    assert 0x2bf02 in calc and 0x2bf04 not in calc and g[0x2bf00]=={0x2bf02,0x2bf04}
    for reg in range(8,12):
        assert origins(code,graph,0x2befa if reg<10 else 0x2bef8,reg)=={0x2bba2+(reg-8)*2}
    for p in (0x2bb9e,0x2bf74):
        for reg in (16,17):
            assert origins(code,graph,p,reg)=={0x2b7e0+(reg-16)*2}
    chain(r,*range(0x2bb9e,0x2bbaa,2))
    chain(r,*range(0x2bef0,0x2befe,2),0x2bf00)
    interval = region(graph,0x2bb9e,PID)
    assert len(interval)==924 and not interval&heatwait.TARGETS
    assert not {0x2b7e0,0x2b7e2}&interval
    # Terminal and sensor failure latches cannot precede accepted M116.
    for p in interval&c.keys():
        assert not heatwait.TARGETS&fault.ticket.reachable(graph,c[p],{0x27754,0x27782,0x2b500})
    assert heatwait.TARGETS&fault.ticket.reachable(graph,c[0x2c7b2],set())


def passive(ins,code,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    chain(r,*range(0x2b21c,0x2b22a,2),0x2b22c,0x2b22e)
    active = region(graph,0x2b22e,0x2b290)
    assert g[0x2b22c]=={0x2b22e,0x2b230}
    assert len(active)==18 and set(c)&active=={0x2b27c,0x2b28c}
    assert not any(op(p)[1].split(', ')[0] in ('r12','r13','r14','r15') for p in active)
    chain(r,0x2b22c,0x2b230,0x2b232,0x2b236)
    chain(r,0x2b04c,0x2b050)
    for p in (0x2b050,0x2b236,0x2b290):
        chain(r,*range(p,p+8,2))
    # Both passive stores have an earlier zero request on this controller.
    clear = local(g|{0x2b04c:set()},[0x2aff0])
    assert 0x2b04c in clear and not any(not g[p] for p in clear)
    after = local(g,[0x2b050])
    assert {p for p in after if not g[p]}=={0x2b064} and not after&c.keys()
    zero = local(g,[DUTY],{0xe3fe:0xe400,0xe406:0xe40a})
    assert zero&c.keys()=={0xe40e} and ARM not in zero
    revoke = local(g|{0xdc7c:set()},[0xdc1e])
    assert 0xdc7c in revoke and all(g[p] for p in revoke)
    assert not any(op(p)[1].startswith('r29,') for p in revoke-{0xdc26})
    # Width and channel arguments are preserved at the sole positive
    # store. Every direct write and every IRQ write clears a duty.
    assert origins(code,graph,ARM,11)=={0xe402}
    assert all(origins(code,graph,ARM,i)=={0xe4d0} for i in (12,13))
    assert origins(code,graph,0xe4c6,17)=={0xe404}
    direct = {p for p,(_,name,_) in ins.items() if name=='sts'
              and op(p)[1].split(', ')[0] in ('0x07ec','0x07ed')}
    assert direct=={0xd90c,0xd910,0x35ac2,0x35ac6}
    assert all(op(p)[1].endswith(', r1') for p in direct)
    assert {p for p,s in objects.expected().items() if {0x7ec,0x7ed}&s}=={0xdb60,0xdb62,0xdc7c}
    for p in (0xedda,0x8fb4,0x7146,0x1e684,0x2780a):
        assert ARM not in fault.ticket.reachable(graph,p,{0xdc98,0x27846})


def check_graph(code,ins,irq,g,r,c):
    out = heatwait.check_graph(code,ins,irq,g,r,c)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x2b222:'r21, 0x41',0x2bf00:'r24, 6',0x15be2:'r24, 0x168e',
        0x2bf74:'r26, r14',0x2bf1c:'r15, r0',0x2b04a:'r24, z',0xe406:'r22, r2',
        0xe56a:'x, r13',0xdc7c:'z, r24',0x2b4fe:'r24, 0x01',0x30cec:'r24, 0xfb'})
    graph = None,g,r,c
    inhibit(ins,code,graph)
    pid(ins,code,graph)
    passive(ins,code,graph)
    fees = faults.prices(ins,irq,g,r,c)
    by_loss = {k:fees[v]['heatWait'] for k,v in enumerate(('any','hotendZero','bedZero','bothZero'))}
    assert by_loss=={0:795,1:783,2:754,3:730}
    # These are upper bounds for the long arm only. The pre-existing
    # short-arm and all subsequent RX selections retain their own proof.
    assert faults.TAIL[0x2d216]==386
    remaining = {}
    for tx in (74,77,78,84):
        remaining[str(tx)] = [(a,b) for a,b in out['participantLoss']
                              if tx+386+by_loss[a&~b]+33>=1280]
    assert remaining['74']==remaining['77']==[]
    assert remaining['78']==remaining['84']==[(1,0),(1,2),(3,2)]
    out.update(heatWaitByLoss=by_loss,unsettledByTX=remaining)
    return out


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
