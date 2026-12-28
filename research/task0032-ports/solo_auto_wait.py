"""Linked X44 #2995 foreground bounds on return from the WAIT interrupt.

Use on the regular or conditional masks after solo_auto_audit. Keep all
unexamined sites and prefixes. No firmware changes or additional services.
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_auto_reentry as entry
import solo_auto_uart as uart
import solo_m400_timing as build

chain,dms,clock = entry.chain,entry.dms,entry.clock
UI,ADVANCE,MOTOR = 0x16108,0x2715c,0x24788
ORIGINAL = {UI:(104,107),ADVANCE:(111,113),MOTOR:(111,116)}


def anchors(ins,target):
    op = partial(dms.axes.op,ins)
    for p,r in ((UI,25),(ADVANCE,29),(MOTOR,28)):
        assert (op(p-2),op(p)) == (('in',f'r{r}, 0x3f'),('cli',''))
    assert [op(p) for p in (0x1613e,0x16142,0x161a2)] == [
        ('lds','r24, 0x0c11'),('cpse','r24, r1'),('cpse','r24, r1')]
    for p in (0x16152,0x16164):
        assert [op(p),op(p+2)] == [('cp','r2, r1'),('cpc','r3, r1')]
    assert [op(p) for p in (0x2716c,0x2716e,0x27170,0x2717a,0x3b9ac)] == [
        ('ldi','r18, 0x00'),('ldi','r19, 0x00'),('movw','r20, r18'),
        ('call','0x3b9ac'),('call','0x3ba30')]
    assert [op(p) for p in (0x3ba34,0x3ba5e,0x3ba60,0x3ba62)] == [
        ('add','r21, r21'),('or','r18, r19'),('or','r18, r20'),('or','r18, r21')]
    for p,kind,q in ((0x16156,'breq',0x1615a),(0x16168,'brne',0x1616c),
                     (0x3ba64,'brne',0x3ba6e),(0x247a0,'rjmp',0x247a8)):
        assert ins[p][1]==kind and target(ins[p][2])==q
    assert [op(p) for p in (0xec38,0xec3c,0x2479a,0x2479e)] == [
        ('lds','r24, 0x0673'),('sbrc','r24, 2')]*2


def local(ins,irq,start,*,tight):
    """Enumerate the complete CLI through OUT, delayed instruction and next.

    Include the successor of SREG as in irq-mask-cfg. If admission was
    immediate instead, the two cumulative costs can only be smaller.
    """
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    target,cost = irq['target'],irq['cost']
    def walk(p,stack,trace,t,remaining):
        width,code,arg = ins[p]
        assert len(trace)<200 and code not in ('sei','reti','ijmp','icall','eicall','eijmp')
        if remaining == 1:
            assert code in ('call','cp','pop','ret','sts'),(hex(p),code)
            yield t,t+cost(code)
            return
        if code=='sts':
            assert int(op(p)[1].split(',')[0],16) not in {
                0x36,0x6f,0x84,0x85,0x88,0x89,0x673,*range(0x4ff,0x503)}
        if code=='out':
            assert op(p)[1].startswith('0x3f,') and not stack and remaining==3
            remaining = 2
        elif remaining==2:
            assert not stack and code in ('rjmp','cpse','pop')
            remaining = 1
        q=p+width
        if code=='call':
            stack = stack+(q,)
            successors = [target(arg)]
        elif code=='ret':
            successors,stack = [stack[-1]], stack[:-1]
        elif code=='rjmp':
            successors = [target(arg)]
        elif code in irq['SKIP']:
            successors = [q,q+ins[q][0]]
        elif code.startswith('br'):
            successors = [q,target(arg)]
        else:
            assert code not in ('rcall','jmp')
            successors = [q]
        if tight:
            if p==0x16168 and 0x16156 in trace:
                # The earlier equal outcome is necessary to reach here.
                assert 0x16158 not in trace and 0x1615a in trace
                assert not any(op(a)[1].split(',')[0] in ('r2','r3') for a in
                               trace[trace.index(0x16156)+1:] if ins[a][1] not in ('cp','cpc'))
                successors=[q]
            if p==0x161a2:
                assert 0x16142 in trace and 0x1613e in trace
                assert not any(op(a)[1].split(',')[0]=='r24' for a in trace[trace.index(0x16142)+1:])
                successors=[successors[int(0x16144 not in trace)]]
            if p==0x3ba64:
                # Right operand is +0. The sign shift at 3ba34 keeps it
                # zero. The OR chain can never set a nonzero result.
                assert all(a in trace for a in (0x2716c,0x2716e,0x27170,0x3ba34,
                                               0x3ba5e,0x3ba60,0x3ba62))
                assert not any(op(a)[1].split(',')[0] in ('r18','r19','r20','r21')
                               for a in trace[trace.index(0x27170)+1:trace.index(0x3ba5e)]
                               if a!=0x3ba34)
                successors=[q]
            if p==0x2479e:
                assert 0x2479a in trace
                successors=[q]
        for v in successors:
            yield from walk(v,stack,trace+(p,),t+edge_cycles(ins,cost,target,(p,),(v,)),remaining)
    return tuple(map(max,zip(*walk(start,(),(),0,3),strict=True)))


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
    anchors(ins,irq['target'])
    uart.reject_changes(partial(anchors,target=irq['target']),ins,{
        0x1613e:'r24, 0x0c10',0x161a2:'r23, r1',0x16164:'r3, r1',
        0x2716c:'r18, 0x01',0x3ba62:'r18, r20',0x2479e:'r24, 1'})
    hardware(ins,irq,archive)
    original = {p:local(ins,irq,p,tight=False) for p in ORIGINAL}
    result = {p:local(ins,irq,p,tight=True) for p in ORIGINAL}
    assert original==ORIGINAL and result=={UI:(99,104),ADVANCE:(108,110),MOTOR:(109,114)}
    return Proof(result)


def hardware(ins,irq,archive):
    op = partial(dms.axes.op,ins)
    target = irq['target']
    # Common epilogue for every regular long commit. OCIE1A restored
    # before the uninterrupted pops. Regular active CTC, no later owner.
    assert [op(p) for p in (0xe93e,0xe942,0xe618)] == [
        ('lds','r24, 0x006f'),('ori','r24, 0x02'),('sts','0x006f, r24')]
    for p,q in ((0xe944,0xe618),(0xe61c,0xe666)):
        assert ins[p][1]=='rjmp' and target(ins[p][2])==q
    tail = [op(p)[0] for p in range(0xe666,0xe6a4,2)]
    assert tail == ['pop']*25+['out','pop','out','pop','pop','reti']
    assert 28*2+2+5 == 63
    assert 128-63+4 < 80 and 17 < min(21,22,23,25)
    assert [op(0x2741c+4*i) for i in range(4)] == [
        ('sts',f'0x{0x4ff+i:04x}, r1') for i in range(4)]
    # An external cancellation can only turn positive into zero. Keep
    # the complete zero-remainder alternative even after cancellation.
    assert [op(0xe92e+4*i) for i in range(4)] == [
        ('sts',f'0x{0x4ff+i:04x}, r{12+i}') for i in range(4)]
    writes = {p for p in ins if ins[p][1]=='sts' and op(p)[1].startswith('0x0673,')}
    assert writes == {0x7bf2,0x7cc0,0x7dd8,0xa722,0x30d6a,0x35f6e}
    peers,_ = clock.wait.nested(ins,irq,archive)
    assert not peers & writes
    # wait.bounds already checks unchanged readiness from ec38 to
    # 31060. Traverse all continuations from this call to the old RETI.
    seen, todo = set(),[(0x31060,(0xe808,))]
    while todo:
        p,stack = todo.pop()
        if (p,stack) in seen:
            continue
        seen.add((p,stack))
        assert p not in writes and len(stack)<12
        w,code,arg = ins[p]
        q = p+w
        if code=='reti':
            assert p==0xe6a2
        elif code=='ret':
            # 31060 itself is in correctionDeadline.
            todo.append((stack[-1],stack[:-1]))
        elif code in ('call','rcall'):
            todo.append((target(arg),stack+(q,)))
        elif code in ('jmp','rjmp'):
            todo.append((target(arg),stack))
        else:
            assert code not in ('eicall','icall','eijmp','ijmp')
            todo.append((q,stack))
            if code.startswith('br'):
                todo.append((target(arg),stack))
            elif code in irq['SKIP']:
                todo.append((q+ins[q][0],stack))
    assert op(0xe804) == ('call','0x30f4e') and (0xe6a2,()) in seen


def profiles(original,row,active,returns,pending,gap,*,first_zero_gap=None):
    """Only for the three checked CLI sites and their preceding IN."""
    for seq in entry.profiles(original,row,active,returns,pending,gap,
                              first_zero_gap=first_zero_gap):
        # One foreground selection, then a positive-remainder Timer1.
        # For IN starts retain the whole profile. For CLI starts, a
        # lower-priority service can only win while Timer1 is not pending.
        if row[0]>1 and seq[0]==row[0] and seq[1]-row[1]==203:
            # At old cost > L-7, 31090 returns the first sample plus one.
            # A positive remainder on a clear flag implies TOP < 3000.
            # Both samples are then ordered without wrap, so TOP equals
            # the last sample plus 128. After the 63-clock epilogue,
            # even allowing four clocks skew, it is pending by RETI+80.
            # On the set flag route it was already pending at RETI.
            # There are at most two instructions of up to five clocks
            # each from this first selection to the next T1 admission.
            # The competing service itself is billed separately.
            assert 80+10 <= row[1]-7
            # Remaining cases cost at most L-7 with a full new entry.
            # entry.profiles has already saved one clock.
            seq = seq[:1]+tuple(x-6 for x in seq[1:])
        yield seq


class Proof:
    def __init__(self,curves):
        self.curves = curves

    def refine(self,case,*,z15=False):
        name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
        charge = 618 if z15 else 625
        group = {k:b for k,b in pairs.items()
                 if k[0] in clock.WAIT and (k[1] in self.curves or k[1]+2 in self.curves)}
        if not group:
            return dict(pairs)
        cap = table | adjusted
        new = {}
        for pc,p in group:
            cli = p if p in self.curves else p+2
            def extend(row):
                return row if cli==p else (1,1+row[0],1+row[1])
            assert tuple(cap[p][:len(extend(ORIGINAL[cli]))])==extend(ORIGINAL[cli])
            row = extend(self.curves[cli])
            new[p] = row + tuple(cap[p][len(row):])
        def solve(pairs,curves,limit):
            model = {0xec24:{1:limit+1},0xec26:{0:limit}}
            return chain.check(pairs,rows,fees,curves,short,{},model,gap,pending,
                               allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        # Motor not yet ready at ec38, or other dispatch via ebf0.
        # The old 409/522 bounds stand without any new-entry adjustment.
        cold = solve([k for k in group if k[1] in (MOTOR-2,MOTOR)],cap,522)
        with patch.object(chain,'walks',partial(profiles,chain.walks)):
            warm = solve(group,new,charge)
        result = dict(pairs)
        for k,b in group.items():
            left = b & (cold.get(k,0) | warm.get(k,0))
            if left:
                result[k] = left
            else:
                result.pop(k)
        return result
