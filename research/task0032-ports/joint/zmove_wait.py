"""X44 #2995, one UDRE which does not retire the Resend marker.

Run linked() on the same verified image as joint.progress. Apply qualify()
only to the residual 84-clock cases after the ordinary first-gap checks.
"""
from collections import Counter
from functools import partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_uart as uart
import solo_tx_marker as marker
from joint import grant_clock, pwmprice, rx_tail, zmove_select, zpath_split

run = rx_tail.pending.run
f = run.front
KEY = 0xec26,0x24788


def selected(head,tail,mark,prior=0):
    """Cost of this UDRE. Snapshot precedes 'prior' successful retirements.

    No publication or reset between the snapshot and this vector.
    mark=None encodes lossFlags bit 7 clear. A current snapshot uses prior=0.
    """
    if not (0<=head<64 and 0<=tail<64 and (mark is None or 0<=mark<64)):
        raise ValueError('Invalid X44 ring index')
    size = (head-tail)&63
    if not 0<=prior<=size:
        raise ValueError('Retirements outside snapshot')
    if prior==size:
        return 61
    if mark is None:
        return 74
    distance = (mark-tail)&63
    if 0<distance<=prior:
        return 74
    return 84 if distance==prior+1 else 78


def ring():
    """Exhaust even prospective or stale marks. Translate the old tail to zero."""
    counts = Counter()
    for head in range(64):
        for mark in (None,*range(64)):
            cap = uart.tx_bound(True,head,0,mark)
            live = mark
            row = []
            for n in range(head+1):
                ticks = selected(head,0,mark,n)
                assert ticks==selected(head,n,live)
                row.append(ticks)
                counts[ticks] += 1
                if n<head and live==n+1:
                    assert ticks==84
                    live = None
                else:
                    assert ticks<=78
            assert cap==max(row) and row.count(84)<=1
    assert sum(counts.values())==65*64*65//2 and counts[84]==2016
    return dict(sorted(counts.items()))


def anchors(ins):
    op = partial(uart.dms.axes.op,ins)
    assert [op(p) for p in (0x29f06,0x29f0a,0x29f0e,0x29f40,0x29f42,0x29f44,
                            0x29f48,0x29f4c,0x29f50,0x29f54,0x29f5e)]==[
        ('lds','r24, 0x066b'),('lds','r25, 0x066a'),('cpse','r24, r25'),
        ('subi','r24, 0xff'),('andi','r24, 0x3f'),('sts','0x066b, r24'),
        ('lds','r25, 0x0629'),('sbrs','r25, 7'),('lds','r25, 0x0628'),
        ('cpse','r24, r25'),('sts','0x0629, r24')]
    assert [op(p) for p in (0x24786,0x24788,0x247ac,0x247ae,0x247b0)]==[
        ('in','r28, 0x3f'),('cli',''),('out','0x3f, r28'),('pop','r28'),('ret','')]


def vector(ins,irq):
    from pwm_sample_state import edge_cycles
    cost,target = irq['cost'],irq['target']
    def walk(p,trace,total):
        assert 0x29ef0<=p<=0x29f62 and p not in trace
        width,code,arg = ins[p]
        if code=='reti':
            assert p==0x29f30
            yield tuple(q for q in trace if q in (0x29f3c,0x29f50,0x29f5e)),total+cost(code)
            return
        if code=='rjmp':
            children = [target(arg)]
        elif code in ('sbrs','cpse'):
            assert width==2 and ins[p+2][0]==2
            children = [p+2,p+4]
        else:
            assert code in ('push','in','eor','lds','ldi','ld','mov','subi','sbci',
                            'andi','sts','out','pop')
            children = [p+width]
        for q in children:
            yield from walk(q,trace+(p,),total+edge_cycles(ins,cost,target,(p,),(q,)))
    rows = sorted(walk(0x29ef0,(),8))
    assert rows==[((),61),((0x29f3c,),74),((0x29f3c,0x29f50),78),
                  ((0x29f3c,0x29f50,0x29f5e),84)]
    return [t for _,t in rows]


def linked(ins,irq):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins)
    uart.reject_changes(anchors,ins,{0x29f06:'r24, 0x066a',0x29f42:'r24, 0x1f',
        0x29f4c:'r25, 6',0x29f50:'r25, 0x0629',0x29f54:'r25, r25',
        0x24786:'r28, 0x3e',0x247ac:'0x3f, r29',0x247ae:'r27'})
    marker.verify(ins,irq['target'])
    # Keep both interpretations of restoring SREG. No store or new
    # interrupt opening on the path from CLI to the single OUT.
    length,pcs = zpath_split.section(ins,irq,KEY[1],0x247ac)
    assert length==108 and KEY[1] in zpath_split.retry.zpath.EARLIER
    op = partial(uart.dms.axes.op,ins)
    for p in pcs:
        code,arg = op(p)
        assert code in ('cli','lds','cpse','rjmp','sbrc','call','brlt','brge','in',
                        'and','andi','lsr','push','pop','breq','sbci','ldi','ret',
                        'cpc','bld','sub','sbc','bst','eor','com','cp','neg')
        assert arg.split(',')[0]!='r28'
    out,pop,ret = map(irq['cost'],('out','pop','ret'))
    assert (out,pop,ret)==(1,2,5)
    assert length+out+pop+ret==116 and 19+max(pop,ret)<116-7
    return dict(paths=vector(ins,irq),snapshots=ring(),waitThroughReturn=116)


def adjust(key,times,when):
    # Only the positive-remainder column after exactly one selection.
    # The checked old WAIT bound above 625-7 forces T1 by RETI+19.
    # If the first foreground selection was that early, the second is
    # by +24. Otherwise some peer won before T1, so the old bound is
    # at most 618. Either way at least seven clocks are saved by the
    # next entry. Return the three previously shared clocks and retain
    # the original upper bounds before the new Timer1 starts.
    i,base = when
    if key==KEY and i==1 and times[i]-base==199:
        assert base==625+116 and times[0]==625+111
        assert times[1:]==tuple(base+t-5 for t in rx_tail.POSITIVE[:6])
        return times[:1]+tuple(base-7+t-2 for t in rx_tail.POSITIVE[:6])
    return times


def rectangles(clock,case,key,split,*,verify=False):
    """Keep 84 for supporting inequalities. Change only the selected TX."""
    result = {}
    assert case[1]==84
    for prices,times,when,slots,a,o in clock.timelines(case,key,split):
        assert a<=231 and o==85
        times = adjust(key,times,when)
        for z,(region,b) in enumerate(zip(f.cost.geometry(),prices,strict=True)):
            mask = case[3][key]&region
            if not mask:
                continue
            args = times,when,b,78,case[2],mask,slots,a,o
            if rx_tail.window(key[0],times,when,84,z):
                data = rx_tail.first_three(*args)
                if verify:
                    brute = rx_tail.orders(*args)
            else:
                data = f.failures(*args)
                if verify:
                    brute = f.independent(*args)
            if verify:
                assert f.dominates(data,brute) and f.dominates(brute,data)
            for point,bits in data.items():
                result[point] = result.get(point,0)|bits
    return result


def qualify(case,split,caps,final):
    """Conditional result only. Never change the supplied 84-clock masks."""
    if not __debug__ or case[1]!=84:
        raise ValueError('Requires verified 84-clock inputs and active assertions')
    run.fewer(final,case[3])
    selected_case = run.base.audit.replace(grant_clock.restrict(case),final)
    clock = pwmprice.Proof(zmove_select.Proof(caps))
    left,_ = f.summarize(selected_case,split,verify=True,evaluate=partial(rectangles,clock))
    run.fewer(left,final)
    return dict(conditional=True,releaseProof=False,selectedTX=78,
                open=run.base.uart.counts(left),
                closed=[[hex(p),hex(q)] for p,q in sorted(final.keys()-left.keys())])
