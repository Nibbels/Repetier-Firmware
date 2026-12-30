"""RF2000-X44 #2995, from TX at 0xe802 after an inner X through RETI.

Pass the clean 1b16d032 source checkout and the original Arduino ZIP.
Requires active assertions and the environment of wait_activewire.
"""
from functools import partial
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activewire as wire

cut = wire.cut
d = cut.resume.d
P,S,WRITE,RETI = 0x31008,0xe83c,0xe854,0xe6a2
CLEAR = {0xe858:0xe85a,0xe862:0xe864}
ZERO = {0xe82c:0xe83a}
# No upper clamp on elapsed age, no idle restart and no late correction.
FUTURE = {0x31052:0x3105c,0x28410:0x28412,0x31076:0x31078,0x3108c:0x3108e}
LARGE = {0x2842e:0x28440}
TURN = {0x28404:0x28406}
# Columns: all D >= 3000, then D < 65280.
TAILS = dict(clear=(499,495),settled=(217,213),noProbe=(352,348),
             future=(487,483),large=(480,476),turn=(484,480),largeTurn=(477,473))
K = dict(future=6002,large=6002,turn=51017,largeTurn=51017)


def anchors(ins,irq):
    op = partial(cut.active.top.late.op,ins)
    def line(pc,items):
        for item in items:
            assert op(pc)==item,(hex(pc),op(pc),item)
            pc += ins[pc][0]
    # The pending subtraction is target minus applied. The sign of r25
    # at level() is compared with bit seven of the cadence state.
    for pc,reg,addr in ((0x30fc8,4,0x46a),(0x30fd8,24,0x46e)):
        line(pc,[('lds',f'r{i+reg}, 0x{addr+i:04x}') for i in range(4)])
    line(0x30fe8,[('sbc' if i else 'sub',f'r{i+4}, r{i+24}') for i in range(4)])
    # The intervening limit check and age calculation do not overwrite
    # r4..7 before these values are copied back to r22..25.
    for pc in ins:
        if 0x1fdfa<=pc<0x1fe8a or 0x30ff0<=pc<0x31060:
            code,args = op(pc)
            assert code in ('cp','cpc') or args.split(',')[0] not in {'r4','r5','r6','r7'}
    line(0x3105c,[('movw','r24, r6'),('movw','r22, r4')])
    line(0x283f8,[('lds','r30, 0x020d'),('mov','r31, r30'),('andi','r31, 0x80'),
                  ('mov','r26, r25'),('andi','r26, 0x80'),('cpse','r26, r31')])
    line(0x31048,[('cp','r18, r1'),('cpc','r19, r1'),('cpc','r20, r1'),
                  ('ldi','r24, 0x01'),('cpc','r21, r24')])
    # Zero result and caller test. A non-null active line with Z bit
    # set fails the admission test even if the line also contains X.
    line(0x30f90,[('ldi','r22, 0x00'),('ldi','r23, 0x00'),('movw','r24, r22')])
    line(0xe824,[('cpc' if i else 'cp',f'r{22+i}, r1') for i in range(4)])
    line(0x30fb0,[('lds','r24, 0x168b'),('lds','r25, 0x168c'),
                  ('call','0x30f0a'),('and','r24, r24')])
    line(0x30f0a,[('movw','r30, r24'),('lds','r24, 0x0aa2'),('cpse','r24, r1')])
    line(0x30f14,[('lds','r25, 0x0486'),('cpse','r25, r1')])
    line(0x30f1c,[('lds','r24, 0x0856'),('cpse','r24, r1')])
    line(0x30f28,[('lds','r24, 0x0a6a'),('cpse','r24, r1')])
    line(0x30f30,[('ldd','r24, z+3'),('mov','r18, r24'),('andi','r18, 0x30')])
    line(0x30f38,[('bst','r24, 6'),('eor','r25, r25'),('bld','r25, 0'),
                  ('ldi','r24, 0x01'),('eor','r25, r24'),('mov','r24, r25'),
                  ('ret',''),('ldi','r25, 0x00')])
    assert op(0x30f24)==('sbiw','r30, 0x00')
    assert op(0x30fc4)==('sbrs','r24, 2')
    for pc,code,dest in ((0x30f12,'rjmp',0x30f46),(0x30f1a,'rjmp',0x30f46),
                         (0x30f22,'rjmp',0x30f42),(0x30f26,'breq',0x30f4a),
                         (0x30f2e,'rjmp',0x30f42),(0x30f36,'breq',0x30f42),
                         (0x30f48,'rjmp',0x30f42),(0x30fbe,'breq',0x30f90),
                         (0x30fc6,'rjmp',0x30f90),(0xe82c,'breq',0xe83a),
                         (0x31052,'brlt',0x3105c)):
        assert ins[pc][1]==code and irq['target'](ins[pc][2])==dest


def corridor(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    rule = cut.active.RULES
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rule.get(u[0],v[0])==v[0])
    pulses = [u for u in nx.descendants(view,start) if u[0]==cut.active.X]
    assert len(pulses)==3
    following = set().union(*(nx.descendants(view,u) for u in pulses))
    origin, = (u for u in following-blocked if u[0]==cut.END)
    h = nx.DiGraph(view.subgraph(nx.descendants(view,origin)|{origin}))
    assert len(h)==386 and set(h)-blocked=={origin} and nx.is_directed_acyclic_graph(h)
    end, = (u for u in h if not h[u])
    assert end[0]==RETI and ins[RETI][1]=='reti'
    for u,v in h.edges:
        h[u][v]['ticks'] = cost(u,v)
    for pc in (0x30f96,0xe82c,S,WRITE,0xe858,0xe862):
        assert not nx.has_path(nx.restricted_view(h,[u for u in h if u[0]==pc],[]),origin,end)
    # Both positive exits necessarily pass P. All other exits clear r22..25.
    without = nx.restricted_view(h,[u for u in h if u[0]==P],[])
    reach = {u[0] for u in nx.descendants(without,origin)}
    assert not reach & {0x3108e,0x3109c} and 0x30f94 in reach
    assert {u[0] for u,v in h.edges if v[0]==0x30f96}=={0x30f94,0x3108e,0x3109c}
    return h,origin,end


def intervals(h,origin,end,gates,omit=()):
    """Shortest and longest arrivals from the same origin on paths to RETI."""
    view = nx.subgraph_view(h,filter_node=lambda u:u[0] not in omit,
                            filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    nodes = nx.ancestors(view,end)|{end}
    assert origin in nodes
    lo,hi = {origin:0},{origin:0}
    for u in nx.topological_sort(view):
        if u not in hi:
            continue
        for v in view[u]:
            if v in nodes:
                price = h[u][v]['ticks']
                lo[v] = min(lo.get(v,10**9),lo[u]+price)
                hi[v] = max(hi.get(v,0),hi[u]+price)
    def span(pc):
        hits = [u for u in hi if u[0]==pc]
        if hits:
            return min(lo[u] for u in hits),max(hi[u] for u in hits)
    return dict(probe=span(P),sample=span(S),write=span(WRITE),tail=hi[end]+5)


def linked(g,start,ins,irq):
    anchors(ins,irq)
    changes = {0x30fc8:'r4, 0x046e',0x30fee:'r7, r26',0x283fe:'r31, 0x40',
               0x28404:'r26, r25',0x3104e:'r24, 0x02',0x30f38:'r24, 5',
               0x30f30:'r24, Z+4',0x30f90:'r22, 0x01',0xe824:'r22, r0'}
    d.uart.reject_changes(partial(anchors,irq=irq),ins,changes)
    h,origin,end = corridor(g,start,ins,irq)
    measure = partial(intervals,h,origin,end)
    assert measure({})['tail']==501
    modes = dict(clear={},settled=ZERO|{0x30f8e:0x30f90},noProbe=ZERO,
                 future=FUTURE,large=FUTURE|LARGE,turn=FUTURE|TURN,
                 largeTurn=FUTURE|LARGE|TURN)
    result = {}
    for key,extra in modes.items():
        rows = [measure(CLEAR|extra|limit,(P,) if key=='noProbe' else ())
                for limit in ({},{0xe816:0xe822})]
        assert tuple(r['tail'] for r in rows)==TAILS[key],(key,rows)
        result[key] = rows
    assert result['clear'][0]==dict(probe=(145,185),sample=(100,386),write=(112,398),tail=499)
    for block in ({0x30fbe:0x30f90},{0x30fc4:0x30fc6}):
        closed = measure(CLEAR|ZERO|block)
        assert not closed['probe'] and closed['tail']<=TAILS['noProbe'][0]
    return dict(states=len(h),operandControls=len(changes),paths=result)

def level_floor(pending,state):
    """Minimum across every elapsed time. The idle reset can only raise it."""
    if (type(pending) is not int or not -(1<<31)<=pending<1<<31 or not pending
            or type(state) is not int or not 0<=state<256):
        raise ValueError('Need a nonzero signed Z delta and an unsigned cadence byte')
    current = 15 if bool(state&128)!=(pending<0) else (state&15)
    small = ((pending+15)&0xffffffff)<31
    assert small==(abs(pending)<=15)
    return max(current,16-abs(pending)) if small else current


def clock(tx,floor,nominal=3000,minimum=None):
    """C and B+C ceilings sufficient for a compare floor from TX selection.

    nominal is a lower bound on D, capped at 32768 to include split orders.
    minimum=None is only for a separately proved zero deadline.
    """
    if (type(tx) is not int or tx not in (74,84) or type(floor) is not int
            or not wire.EARLY<=floor<=1532 or type(nominal) is not int
            or not 3000<=nominal<=32768 or
            (minimum is not None and (type(minimum) is not int or
                                      minimum not in range(6002,51018,3001)))):
        raise ValueError('Invalid timer certificate')
    c = nominal-floor-d.SKEW
    assert d.SKEW==4 and c+tx+499+128+4<nominal<61000
    total = None if minimum is None else minimum-floor-d.SKEW
    if total is not None:
        # Even the unrestricted probe precedes the calculated deadline.
        assert total+tx+185+4<minimum<=51017<0x18e92<1<<24
    return dict(timer=floor,counter=c,agePlusCounter=total)


def cases():
    modes = cut.s.fees()
    stop = cut.direct.fees()
    assert [modes['valid'],*stop['valid']]==[685,691,692,768]
    assert stop['bothZeroNoDir']==[618,619,695]
    assert stop['bothZeroNoDirIdle']==[612,613,689]
    for reason in cut.REASONS:
        for tx in (74,84):
            yield reason,tx,'any','noProbe',False
            yield reason,tx,'any','large',True
    for reason in cut.REASONS[:3]:
        for tx in (74,84):
            yield reason,tx,'valid','large',True
    for tx in (74,84):
        yield 'heatWait',tx,'bothZeroNoDir','large',True
        yield 'heatWait',tx,'bothZeroNoDirIdle','largeTurn',True
    yield 'heatWait',74,'bothZeroNoDir','largeTurn',False
    yield 'heatWait',84,'bothZeroNoDirIdle','large',True


def rows():
    """Each row independently bounds both T and the third completion."""
    assert wire.term.TICKS==149 and cut.s.gap.TICKS[cut.s.gap.P]==227
    assert (wire.EARLY,wire.STEP,wire.R,wire.READ)==(1179,640,82,33)
    result = {}
    for reason,tx,key,mode,unsplit in cases():
        idx = cut.REASONS.index(reason)
        f1 = cut.direct.fees()[key][idx-1] if idx else cut.s.fees()[key]
        tail = TAILS[mode][int(unsplit)]
        m = tx+tail+f1
        # wait_activewire starts at 1150. Inflate smaller bounds.
        admission = wire.direct(cut.CLI if idx else cut.SET,max(m,1150))
        floor,third = admission['lateTimer'],admission['lateThird']
        assert third==max(1280,m+34)
        assert mode in K or mode=='noProbe'
        limits = clock(tx,floor,minimum=K.get(mode))
        name = '/'.join((reason,str(tx),key,mode,'unsplit' if unsplit else 'anyD'))
        result[name] = dict(tail=tail,mask=f1,first=m,third=third,
                            remaining=1246-tail-f1,**limits)
    assert len(result)==28
    return result


def cadence():
    levels = d.cadence()
    assert levels==list(range(6002,51018,3001))
    # Every delta outside the exact inverse image of the braking branch
    # follows the same sign-specific instructions as +16 or -16.
    for n in range(1,17):
        samples = [(level_floor(p,s),bool(s&128)!=(p<0))
                   for p in (n,-n) for s in range(256)]
        assert min(l for l,_ in samples)==16-n
        assert {l for l,turn in samples if turn}=={15}
    assert K==dict(future=levels[0],large=levels[0],turn=levels[15],largeTurn=levels[15])
    return levels


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    linked_rows = []
    def visit(g,start,ins,irq,*args):
        assert cut.linked(root,archive,g,start,ins,irq,*args)==cut.TAILS
        terminal = cut.s.gap.linked(g,start,ins,irq,archive=archive)
        assert terminal['pressure']==227 and terminal['top']==3000
        linked_rows.append(linked(g,start,ins,irq))
    d.solo_tx_phase.run(root,archive,follow=visit)
    proof, = linked_rows
    for tx in (74,84):
        assert max(cut.before(tx)['shortWithOneA'].values())<wire.EARLY
    return dict(archive=cut.s.fault.m.ARCHIVE,linked=proof,ticks=cadence(),rows=rows(),
                firstGapOnly=True,conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('Expected source checkout and Arduino #2995 ZIP')
    print('WAIT_ACTIVERETURN',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
