"""X44 #2995. Paired revocations and zero-wait reentry on two callers.

Run on the verified solo_auto_audit case with its original Timer1 costs.
Keep all later foreground bounds and all unexamined pairs unchanged.
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_auto_uart as uart
import solo_m400_timing as build

chain,dms,clock = uart.chain,uart.dms,uart.clock
CALLERS = {0x15686:171, 0x29b16:173}
TIGHT = {0x15686:169, 0x29b16:171}


def anchors(ins,irq):
    op = partial(dms.axes.op,ins)
    for p,r in ((0x15686,17),(0x29b16,29),(0xd854,28)):
        assert [op(p-2),op(p)] == [('in',f'r{r}, 0x3f'),('cli','')]
    assert [op(p) for p in (0x15698,0x29b28,0xd86e,0xd872)] == [
        ('call','0xd850')]*2+[('call','0x1ebce')]*2
    assert [op(p) for p in (0xd8a8,0x156ae,0x29b42)] == [
        ('out',f'0x3f, r{r}') for r in (28,17,29)]
    assert [op(p) for p in (0x1ebec,0x1ebf0,0x1ebf4,0x1ebf6,0x1ebfa)] == [
        ('lds','r24, 0x043c'),('cpi','r24, 0x03'),('ldi','r24, 0x02'),
        ('sts','0x043c, r24'),('ret','')]
    assert ins[0x1ebf2][1]=='brne' and irq['target'](ins[0x1ebf2][2])==0x1ebfa
    assert all((2 if x==3 else x)!=3 for x in range(256))
    clock.anchors(ins,irq)


def first(ins,irq,start,*,tight):
    """Charge the full masked section and the successor of SREG restore."""
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    target = irq['target']

    def walk(p,stack,trace,t,delay):
        width,code,_ = ins[p]
        assert len(trace)<200 and code in {
            'call','ret','rjmp','brne','breq','brcs','cpse','cli','in','out','push',
            'pop','ldi','lds','sts','cpi','andi','ori','and','subi'}
        if delay:
            assert not stack and p in (0x156b0,0x29b44) and code in ('rjmp','pop')
            yield t+irq['cost'](code)
            return
        if code=='sts':
            addr = int(op(p)[1].split(',')[0],16)
            # No cancellation, new TOP or acknowledge before the first
            # selection. The nested restore at d8a8 restores I=0.
            assert addr not in {0x36,0x6f,0x84,0x85,0x88,0x89,*range(0x4ff,0x503)}
            if addr==0x43c:
                assert p in (0x1ebf6,0xd880)
        if code=='out':
            if stack:
                assert p==0xd8a8 and trace.index(0xd852)<trace.index(0xd854)
                assert [v for v in trace[trace.index(0xd852):]
                        if op(v)[1].split(',')[0]=='r28']==[0xd852]
            else:
                assert p in (0x156ae,0x29b42)
                delay=True
        q=p+width
        if code=='call':
            stack=stack+(q,)
            out=[target(ins[p][2])]
        elif code=='ret':
            out,stack=[stack[-1]],stack[:-1]
        elif code=='rjmp':
            out=[target(ins[p][2])]
        elif code=='cpse':
            out=[q,q+ins[q][0]]
        elif code.startswith('br'):
            out=[q,target(ins[p][2])]
        else:
            out=[q]
        if p==0x1ebf2:
            assert trace[-2:]==(0x1ebec,0x1ebf0)
            if p in trace:
                # The first call either saw a different value, or wrote
                # 2. Neither case permits 3 at the second comparison.
                assert trace.count(p)==1 and stack[-1]==0xd876
                i=trace.index(p)
                assert trace[i+1:trace.index(0x1ebfa)] in ((),(0x1ebf4,0x1ebf6))
                assert trace[trace.index(0x1ebfa)+1]==0xd872 and 0xd880 not in trace
                if tight:
                    out=[0x1ebfa]
            else:
                assert stack[-1]==0xd872
        for v in out:
            c=edge_cycles(ins,irq['cost'],target,(p,),(v,))
            yield from walk(v,stack,trace+(p,),t+c,delay)
    return max(walk(start,(),(),0,False))


def prepare(root,archive):
    if not __debug__:
        raise RuntimeError('Assertions required')
    root,archive = Path(root).resolve(),Path(archive).resolve()
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    assert sha256(archive.read_bytes()).hexdigest()==build.ARCHIVE
    with ZipFile(archive) as z:
        listing = z.read('RF2000-X44/disassembly.txt').decode()
    pattern = r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$'
    ins = {int(m[1],16):(len(bytes.fromhex(m[2])),m[3],m[4]) for line in listing.splitlines()
           if (m:=re.match(pattern,line))}
    anchors(ins,irq)
    uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xd872:'0x1ec00',0x1ebec:'r24, 0x043b',0x1ebf0:'r24, 0x04',
        0x1ebf4:'r24, 0x03',0x1ebf6:'0x043b, r24',0xe80e:'r17, 0xfe'})
    assert {p:first(ins,irq,p,tight=False) for p in CALLERS}==CALLERS
    bounds = {p:first(ins,irq,p,tight=True) for p in CALLERS}
    assert bounds==TIGHT
    return bounds


def refine(proof,case):
    assert proof==TIGHT
    name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
    out = dict(pairs)
    for pc,expected,kind in ((0x31464,{1:555},None),(0xe7f6,{0:505},'zero')):
        group = {k:b for k,b in pairs.items() if k[0]==pc and k[1] in proof}
        if not group:
            continue
        assert costs[pc]==expected and (pc in dms.NULL)==(kind is None)
        caps = table | adjusted if kind is None else table
        curves = {}
        for _,p in group:
            assert caps[p][0]==CALLERS[p] and len(caps[p])==7
            curves[p]=(proof[p],)+tuple(caps[p][1:])
        active,returns = (short,{}) if kind is None else fresh
        # clock.timer already established 501 for the no-split e7f6
        # return, 505 in general, and the two-clock saving at e796.
        # The foreground check above extends its no-cancellation premise.
        walk = chain.walks if kind is None else partial(clock.profiles,chain.walks,kind=kind)
        with patch.object(chain,'walks',walk):
            result = chain.check(group,rows,fees,curves,active,returns,costs,gap,pending,
                            allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        for k,b in group.items():
            left=b & result.get(k,0)
            if left:
                out[k]=left
            else:
                del out[k]
    return out
