"""X44 #2995, one COMPA opportunity before a foreground E drain.

Apply only after the regular RX model with the foreground no-rearm
hypothesis and the 0xec24/26 WAIT exits. No RETI discounts here.
"""
from functools import cache, partial
from hashlib import sha256
from pathlib import Path
import re
import runpy
import sys

import solo_auto_build as builds
import solo_irq_objects as objects
import solo_irq_preserve as raw
import solo_tx_balance_cut as balance
from solo_auto_uart import chain, dms, m, prices, reject_changes

GUARDS = {0xa45,0x809,0xaa2,*range(0xa3a,0xa3e)}
DRAIN, ARM = 0x2eeb0, 0x2edac
CLI = (0x13ace,0x28262)
PAIRS = {(0xec24,p) for p in CLI} | {(0xec26,p-2) for p in CLI}


def check_guards(ins,target):
    op = partial(dms.axes.op,ins)
    for p,q,addr in ((0xd918,0x2edb4,0xa45),(0xd930,0x2edd6,0x809),(0xd938,0x2edde,0xaa2)):
        assert op(p)==op(q)==('lds',f'r18, 0x{addr:04x}')
        assert op(q+4)==('cpse','r18, r1')
    for j in range(4):
        assert op(0xd91c+4*j)==('lds',f'r{24+j}, 0x{0xa3a+j:04x}')
        assert op(0x2edbc+4*j)==('lds',f'r{20+j}, 0x{0xa3a+j:04x}')
    assert [op(p) for p in (0x2edcc,0x2edce,0x2edd0)]==[
        ('or','r20, r21'),('or','r20, r22'),('or','r20, r23')]
    for p in (0xd92c,0xd934,0xd93c):
        assert op(p)==('cpse','r18, r1') and target(ins[p+2][2])==0xd99e
    assert [op(p) for p in (0xd940,0xd942,0xd944)]==[
        ('sbiw','r24, 0x00'),('cpc','r26, r1'),('cpc','r27, r1')]
    assert op(0xd946)[0]=='breq' and target(ins[0xd946][2])==0xd9a8
    for p,q in ((0x2edb0,0x2edb4),(0x2edd2,0x2edd6)):
        assert op(p)[0]=='brne' and target(ins[p][2])==q
    for p,reg in ((0x13acc,28),(0x28260,15)):
        assert op(p)==('in',f'r{reg}, 0x3f') and op(p+2)==('cli','')
    assert op(0xec24)==('nop','') and op(0xec26)==('cli','')


def preserve(code,ins):
    """No guard changes after the COMPA tests or through the old RETI."""
    op = partial(dms.axes.op,ins)
    def writes(pcs,v):
        assert not {ins[p][1] for p in pcs} & {'lac','las','lat','xch'}
        hits = {p for p in pcs if ins[p][1]=='sts' and raw.word(code,p+2) in GUARDS}
        indirect = {p for p in pcs if ins[p][1] in ('st','std')}
        targets = objects.walk(code,v)
        for p in indirect:
            assert targets[p] and targets[p].isdisjoint(GUARDS)
        return hits,indirect

    # A above 164 must reach da26 (including the pulse path).
    # All four comparisons must have succeeded on that path.
    graph = {}
    _,pcs,*_ = raw.audit(code,21,edges=graph)
    assert writes(pcs,21)==({0xd900},{0xda46,0xda48})
    assert op(0xd900)==('sts','0x0809, r24')
    def reach(start,stop):
        seen,todo = set(),[(start,())]
        while todo:
            u = todo.pop()
            if u not in seen:
                seen.add(u)
                if u[0] not in stop:
                    todo.extend(graph[u])
        return {p for p,_ in seen}
    assert 0xda44 not in reach(0xd8cc,{0xda26}) and 0xda26 in pcs
    for p in (0xd918,0xd92c,0xd930,0xd934,0xd938,0xd93c,0xd940,0xd946):
        assert 0xda26 not in reach(0xd8cc,{p})
    assert 0xda26 not in reach(0xd99e,set()) | reach(0xd9a8,set())
    assert 0xd900 not in reach(0xd918,set())

    # After an A selected on the NOP there can be no further selection
    # inside the old Timer1 on this exit. Each first SEI below has a
    # delayed successor followed by an open instruction, even on CALL.
    graph = {}
    raw.audit(code,17,edges=graph)
    sei = {0x2d212:'nop',0x31452:'ldd',0x314a8:'call',0x314e8:'rjmp'}
    tail = reach(0xec26,set(sei))
    assert len(tail)==882 and writes(tail,17)==(set(),{0x28470})
    assert {p for p in tail if ins[p][1]=='sei'}==set(sei)
    assert {p for p in tail if ins[p][1]=='reti'}=={0xe6a2}
    for p,first in sei.items():
        assert op(p+2)[0]==first
        reached = {v[0] for u in graph if u[0]==p for v in graph[u]}
        assert reached=={p+2}
    assert {p for p in tail if ins[p][1]=='sts' and raw.word(code,p+2)==0x6e}=={0x2ee72}
    assert op(0x2ee70)==('ori','r19, 0x02') and op(0x2ee72)==('sts','0x006e, r19')


def foreground(ins,irq):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    target,cost = irq['target'],irq['cost']
    # Preserve the reviewed drain and both startTimer invocations.
    code = {p:op(p) for p in sorted(ins) if ARM<=p<=0x2eeee}
    assert sha256(str(code).encode()).hexdigest()=='fb29a1f2fdc04c060e28b9a088b0b49e05a2f69be8f94f92dbceb4c18aa2c655'
    assert not {p for p in code if op(p)[0]=='sts' and int(op(p)[1].split(',')[0],16) in GUARDS}
    assert not {op(p)[0] for p in code} & {'st','std','sei','lac','las','lat','xch'}
    assert [op(p) for p in (0x2eecc,0x2eed0,0x2eed4,0x2eed8,0x2eedc,0x2ee06,0x2ee0a)]==[
        ('sts','0x0a43, r24'),('sbiw','r28, 0x00'),('lds','r22, 0x006e'),
        ('sbrc','r22, 1'),('movw','r24, r28'),('lds','r24, 0x0a43'),('and','r24, r24')]
    assert target(ins[0x2eede][2])==ARM and target(ins[0x2ee0c][2])==0x2ee76

    def bound(start,gates,*,limit=None):
        @cache
        def walk(p):
            if p==0x2ee72:
                return None  # The foreground cannot rearm COMPA here.
            w,name,arg = ins[p]
            nxt = p+w
            if name=='ret':
                assert limit is None
                return cost(name)
            if name=='out' and limit is not None:
                assert p in (0x13ad8,0x13b00,0x2826c,0x282aa)
                assert ins[nxt][1] in ('ldi','pop')
                return cost(name)+cost(ins[nxt][1])
            extra = 0
            choices = (nxt,)
            if name=='call':
                if limit is not None:
                    assert target(arg)==DRAIN
                    extra = limit
                else:
                    extra = walk(target(arg))
            elif name in ('jmp','rjmp'):
                choices = (target(arg),)
            elif name.startswith('br'):
                choices = (nxt,target(arg))
            elif name in irq['SKIP']:
                choices = (nxt,nxt+ins[nxt][0])
            else:
                assert name not in ('sei','reti','icall','eicall','ijmp','eijmp')
            if limit is not None:
                assert name not in ('sts','st','std')
            assert gates.get(p,choices[0]) in choices
            return max((extra+edge_cycles(ins,cost,target,(p,),(q,))+t for q in choices
                       if q==gates.get(p,q) and (t:=walk(q)) is not None),default=None)
        return walk(start)

    # Given a residual and OCIE0A clear, the second call sees draining=1.
    # With all four tests successful, every exit would pass the rearm.
    guarded = {0x2edb0:0x2edb4,0x2edb8:0x2edbc,0x2edd2:0x2edd6,
               0x2edda:0x2edde,0x2ede2:0x2ede6,0x2ee0c:0x2ee0e}
    assert bound(ARM,guarded) is None
    assert bound(ARM,{p:q for p,q in guarded.items() if p!=0x2ee0c})==58
    # Otherwise OCIE0A is set or the final balance is zero. In the
    # latter case both tests use that same zero as in solo_tx_fg_drain.
    enabled = {0x2eea8:0x2eeae,0x2eed8:0x2eeda}
    zero = {0x2edb0:0x2edb2,0x2eec8:0x2eeca,0x2eed2:0x2eee2,0x2eee6:0x2eeea}
    assert bound(DRAIN,enabled)==75 and bound(DRAIN,zero)==78
    caps = {p:bound(p,{},limit=78) for p in CLI}
    assert caps=={0x13ace:98,0x28262:95}
    return caps


def prepare(archive,root):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    build = builds.inspect(archive)
    assert build.info['archiveSha256']==m.ARCHIVE and build.parts['elf']==m.ELF
    root = Path(root).resolve()
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    pattern = r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$'
    ins = {int(match[1],16):(len(bytes.fromhex(match[2])),match[3],match[4]) for line in build.listing.decode().splitlines()
           if (match:=re.match(pattern,line))}
    check_guards(ins,irq['target'])
    reject_changes(partial(check_guards,target=irq['target']),ins,{
        0xd918:'r18, 0x0a44',0x2edd6:'r18, 0x0808',0x2ede2:'r18, r2',
        0xd942:'r25, r1',0x2edcc:'r20, r23',0x28260:'r15, 0x3e'})
    assert balance.cap(ins,irq)==(188,164)
    preserve(build.flash[:build.text_size],ins)
    return foreground(ins,irq)


def refine(proof,case):
    name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
    group = PAIRS & pairs.keys()
    if not group:
        return dict(pairs)
    caps = {}
    for pc,p in group:
        j = int(pc==0xec24)
        assert pc in dms.NULL and p not in adjusted and costs[pc]=={j:625+j}
        i = 1-j
        row = tuple(table[p])
        assert row[:i]==(1,)*i and p+2*i in CLI
        caps[p] = row[:i]+(proof[p+2*i]+i,)+row[i+1:]
    # Keep every pre-CLI opportunity, including a new Timer1 which does
    # not return by selection seven. The first case covers both a short
    # A and orders without any A.
    for a,curves in ((164,table),(233,caps)):
        out = chain.check(group,rows,fees,curves,short,{},costs,gap,pending,
            allowed=partial(prices.allowed,tx=tx,earliest=first,a=a),prefixes=inside)
        assert not out
    return {k:b for k,b in pairs.items() if k not in group}


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('Pass Arduino #2995 ZIP and 1b16d032 checkout.')
    print('RX_DRAIN',prepare(*sys.argv[1:]),'releaseProof=False')
