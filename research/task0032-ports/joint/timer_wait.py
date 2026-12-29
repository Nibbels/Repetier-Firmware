"""X44 #2995, WAIT across sensor revocation, Advance and heater sampling."""
from functools import partial

import solo_auto_joint as joint
import solo_auto_wait as wait
import solo_auto_frontier as frontier
import solo_auto_scanentry as entry

IN, CLI, BRANCH = 0xd852, 0xd854, 0x1f40e


def anchors(ins,irq):
    joint.anchors(ins,irq)
    op = partial(joint.dms.axes.op,ins)
    assert [op(p) for p in (0xd876,0xd87a,0xd87e,0xd880,0xd8aa,0xd8ac)] == [
        ('lds','r24, 0x043c'),('and','r24, r24'),('ldi','r24, 0x01'),
        ('sts','0x043c, r24'),('pop','r28'),('ret','')]
    assert ins[0xd87c][1]=='breq' and irq['target'](ins[0xd87c][2])==0xd884
    assert ins[BRANCH][1]=='brcc' and irq['target'](ins[BRANCH][2])==0x1f412
    assert ins[0x1f410][1]=='rjmp' and irq['target'](ins[0x1f410][2])==0x1f520
    assert op(0x1f412)==('in','r10, 0x3f') and op(0x1f414)==('cli','')
    assert op(0x2715e)==('call','0x1ebce')
    assert op(0xe83c)==('lds','r24, 0x0084')
    assert op(0xe858)==op(0xe862)==('sbis','0x16, 1')


def section(ins,irq):
    """Enumerate both calls through OUT and its successor.

    As in solo_auto_joint r28 saved SREG before CLI. This time the
    restoration enables IRQs, so allow both immediate and delayed entry.
    """
    from pwm_sample_state import edge_cycles
    op = partial(joint.dms.axes.op,ins)
    target,cost = irq['target'],irq['cost']

    def walk(p,stack,trace,t):
        size,code,arg = ins[p]
        assert len(trace)<100 and code in {
            'call','ret','brne','breq','cli','out','ldi','lds','sts','cpi','andi','ori','and'}
        if code=='sts':
            addr = int(op(p)[1].split(',')[0],16)
            assert addr not in {0x36,0x6f,0x84,0x85,0x88,0x89,*range(0x4ff,0x503)}
            if addr==0x43c:
                assert p in (0x1ebf6,0xd880)
        assert op(p)[1].split(',')[0]!='r28'
        if code=='out':
            assert not stack and p==0xd8a8
            assert trace.count(0x1ebf2)==2 and trace.count(0x1ebf6)<=1
            immediate = t+cost('out')
            delayed = immediate+cost('pop')
            yield immediate,delayed,delayed+cost('ret')
            return
        q=p+size
        if code=='call':
            assert p in (0xd86e,0xd872)
            stack=stack+(q,)
            successors=[target(arg)]
        elif code=='ret':
            successors,stack=[stack[-1]],stack[:-1]
        elif code.startswith('br'):
            successors=[q,target(arg)]
        else:
            successors=[q]
        if p==0x1ebf2:
            assert trace[-2:]==(0x1ebec,0x1ebf0)
            if p in trace:
                assert trace.count(p)==1 and stack==(0xd876,)
                assert trace[trace.index(p)+1:trace.index(0x1ebfa)] in ((),(0x1ebf4,0x1ebf6))
                assert trace[trace.index(0x1ebfa)+1]==0xd872
                # 3 -> 2, all other starting bytes unchanged.
                successors=[0x1ebfa]
            else:
                assert stack==(0xd872,)
        for v in successors:
            elapsed = edge_cycles(ins,cost,target,(p,),(v,))
            yield from walk(v,stack,trace+(p,),t+elapsed)

    rows = list(walk(CLI,(),(),0))
    return min(r[0] for r in rows),max(r[1] for r in rows),max(r[2] for r in rows)


def admission(ins,irq,archive):
    """Time every unflagged commit through RETI and the shortest peer prefixes."""
    from pwm_sample_state import edge_cycles
    from solo_irq_preserve import VECTORS
    cost,target = irq['cost'],irq['target']
    def suffix(p,trace,t):
        w,code,arg = ins[p]
        assert len(trace)<90 and code in {
            'lds','sts','subi','sbci','cp','cpc','brcc','movw','sbis','rjmp',
            'ldi','sub','sbc','mov','ori','pop','out','reti'}
        if code=='reti':
            assert p==0xe6a2 and 0xe85a in trace and 0xe864 in trace
            assert 0xe92e in trace and 0xe618 in trace
            yield t+cost(code)
            return
        if code=='sbis':
            assert p in (0xe858,0xe862)
        if code=='rjmp':
            children = [target(arg)]
        elif code=='brcc':
            children = [p+w,target(arg)]
        else:
            children = [p+w]
        for q in children:
            elapsed = edge_cycles(ins,cost,target,(p,),(q,))
            yield from suffix(q,trace+(p,),t+elapsed)
    assert list(suffix(0xe83c,(),0))==[113]*4
    latest = 128-113+4
    for v in (21,22,23,25):
        pc = VECTORS[v]
        prologue = [ins[pc+2*i][:2] for i in range(10)]
        assert all(w==2 and op in ('in','push','eor') for w,op in prologue)
        # Exclude entry itself from this lower bound.
        assert sum(cost(op) for w,op in prologue)+cost('reti')>latest
    peers,_ = wait.clock.wait.nested(ins,irq,archive)
    for p in peers:
        code,arg = joint.dms.axes.op(ins,p)
        if code in ('out','sbi','cbi','sts'):
            addr = int(arg.split(',')[0],16) + (0 if code=='sts' else 32)
            assert addr not in {0x36,0x6f,0x84,0x85,0x88,0x89,*range(0x4ff,0x503)}


def advance(ins,irq,build):
    """Combine the sensor invariant with the zero comparison on Advance."""
    from pwm_sample_state import edge_cycles
    op = partial(joint.dms.axes.op,ins)
    assert b'00800432 0000001a D Printer::senseOffsetControl' in build.symbols.splitlines()
    start = build.text_size + 0x438 - 0x200
    assert build.flash[start:start+5] == bytes((0,0,0,0,1))
    _,graph,rev,calls = entry.fg.graph(build.flash[:build.text_size])
    entry.anchors(ins)
    entry.sensor(ins,graph,rev,calls)
    wait.anchors(ins,irq['target'])
    pc=wait.ADVANCE
    assert calls[pc+2]==0x1ebce and op(pc)==('cli','')
    cost,target = irq['cost'],irq['target']
    def path(p,trace,t):
        size,code,arg = ins[p]
        assert code in ('lds','sts','ldi','ori','andi','and','cpi','brne','breq','ret')
        if code=='ret':
            assert p==0x1ebfa
            yield t+cost(code), (0x1ebd8 in trace and 0x1ebf6 in trace)
            return
        edges = [p+size]
        if code.startswith('br'):
            edges.append(target(arg))
        for q in edges:
            elapsed = edge_cycles(ins,cost,target,(p,),(q,))
            yield from path(q,trace+(p,),t+elapsed)
    paths = list(path(0x1ebce,(),0))
    assert len(paths)==4 and min(t for t,_ in paths)>19
    # The unmodified local walk covers all four independent revocation
    # choices at the front of the same CLI. Its floating-point reduction
    # depends only on the following code, with r18:r21 reloaded as +0.
    gain = max(t for t,_ in paths)-max(t for t,bad in paths if not bad)
    assert gain==2
    assert wait.local(ins,irq,pc,tight=False)==(111,113)
    row = wait.local(ins,irq,pc,tight=True)
    assert row==(108,110)
    return tuple(t-gain for t in row)


def check(ins,irq,archive,build):
    anchors(ins,irq)
    joint.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xd872:'0x1ec00',0x1ebf4:'r24, 0x03',0xd8aa:'r29',0xd876:'r24, 0x043b',
        0x1f412:'r10, 0x3d',0xe862:'0x16, 0',0x2715e:'0x1ebd0'})
    wait.hardware(ins,irq,archive)
    admission(ins,irq,archive)
    lower,first,second = section(ins,irq)
    assert lower==93>80 and (first,second)==(103,108), (lower,first,second)
    a,b = advance(ins,irq,build)
    return {CLI:(first,second), IN:(1,first+1,second+1), BRANCH:(),
            wait.ADVANCE:(a,b), wait.ADVANCE-2:(1,a+1,b+1)}


def timelines(branch,key,split,limit,caps):
    pc,p = key
    if pc not in frontier.clock.WAIT or p not in caps:
        yield from frontier.timelines(branch,key,split,limit)
        return
    assert limit is None and pc in frontier.dms.NULL
    j = int(pc==0xec24)
    old = branch[10][pc]
    assert set(old)=={j} and old[j]-j in (625,618)
    curve = branch[5].get(p,branch[4][p])
    cap = caps[p] + tuple(curve[len(caps[p]):])
    cap = tuple(map(min,zip(curve,cap,strict=True)))
    refined = (*branch[:5],{p:cap},*branch[6:])
    for times,when,slots in frontier.timelines(refined,key,split,limit):
        i,base = when
        early = (p in (CLI,wait.ADVANCE) and i>j) or (p==BRANCH and i>j+1)
        if early and i<7 and times[i]-base==203:
            # A long WAIT with positive remainder forces T1 by +19.
            # From CLI this is before the first selection. At BRANCH
            # even the first peer finishes too late for a second peer
            # to win. Both cases therefore require the old tail <=L-7.
            # The prior joint bound removed one clock in times only.
            when = i,base-7
            times = times[:j] + tuple(t-(7 if k<i else 6)
                                       for k,t in enumerate(times[j:],j))
        yield times,when,slots
