"""X44 #2995, couple the old Z clock and OCR1A with the first new Timer1.
Same three arguments and regular invocation class as solo_tx_fg_inhibit.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_fg_inhibit as prior
import solo_tx_cmp_wait as wait
import solo_tx_retry as retry

chain, dms = prior.chain, prior.dms
WAIT = {0xec24, 0xec26}
RETRY = {0xe7a8, 0x2d216}
FIRST = {0xe40c, 0x15686}


def anchors(ins, irq):
    op = partial(dms.axes.op,ins)
    for p,r in ((0x2dc5e,8),(0x31014,8),(0xe6a4,24)):
        assert [op(p+4*i) for i in range(4)] == [
            ('lds',f'r{r+i}, 0x{0x208+i:04x}') for i in range(4)]
    assert [op(p) for p in range(0x2dc6e,0x2dc7e,2)] == [
        ('ldi',f'r{22+i}, 0x{b:02x}') for i,b in enumerate((0,2,0,0))] + [
        ('sbc' if i else 'sub',f'r{22+i}, r{8+i}') for i in range(4)]
    assert [op(p) for p in range(0x2dc7e,0x2dc8a,2)] == [
        ('mov','r15, r1'),('mov','r14, r1')] + [
        ('cpc' if i else 'cp',f'r{12+i}, r{22+i}') for i in range(4)]
    assert [op(p) for p in (0x2d270,0x2d274,0xe61e,0xe622)] == [
        ('lds','r12, 0x0084'),('lds','r13, 0x0085'),('lds','r18, 0x0088'),('lds','r19, 0x0089')]
    assert [op(p) for p in range(0xe6c2,0xe6d8,2)] == [
        ('add','r24, r18'),('adc','r25, r19'),('adc','r26, r1'),('adc','r27, r1'),
        ('adiw','r24, 0x01'),('adc','r26, r1'),('adc','r27, r1'),('sbiw','r24, 0x00'),
        ('cpc','r26, r1'),('ldi','r17, 0x01'),('cpc','r27, r17')]
    for p,m,t in ((0x2dc8a,'brge',0x2dc8e),(0xe6d8,'brlt',0xe6e2),
                  (0xe816,'brcs',0xe822),(0xe798,'rjmp',0xe7a0)):
        assert ins[p][1]==m and irq['target'](ins[p][2])==t
    assert [op(p) for p in (0xe78a,0xe78c,0xe78e,0xe792,0xe796)] == [
        ('ldi','r24, 0x48'),('ldi','r25, 0xee'),('sts','0x0089, r25'),
        ('sts','0x0088, r24'),('sbis','0x16, 1')]
    assert [op(p) for p in range(0xe80c,0xe816,2)] == [
        ('cp','r12, r1'),('ldi','r17, 0xff'),('cpc','r13, r17'),
        ('cpc','r14, r1'),('cpc','r15, r1')]
    assert 0xee48 == 61000
    # Positive signed deadline 512-base >= 0xff00, or a positive
    # unsaturated age below 0x18e92. TOP is a 16-bit unsigned word.
    for lo,hi in ((512-0x7fffffff,512-0xff00),(1-65535,0x18e92-1)):
        assert -2**31 <= lo <= hi and hi + 65535 + 1 < 0x1000000
    assert 2560 + 204 < min(32768, 0xff00, 61000)


def timer(g,start,ins,irq,archive):
    from pwm_sample_state import edge_cycles
    anchors(ins,irq)
    for p,arg in ((0x2dc70,'r23, 0x03'),(0xe6d4,'r17, 0x02'),(0xe78c,'r25, 0x01'),
                  (0xe80e,'r17, 0xfe'),(0x31014,'r8, 0x0209')):
        w,m,_ = ins[p]
        try:
            anchors(ins | {p:(w,m,arg)},irq)
        except AssertionError:
            continue
        raise AssertionError(('accepted',hex(p)))
    op = partial(dms.axes.op,ins)
    def cycles(u,v):
        return edge_cycles(ins,irq['cost'],irq['target'],u,v)
    peers,_ = wait.nested(ins,irq,archive)
    writes = {p for p in ins if ins[p][1]=='sts' and
              int(op(p)[1].split(',')[0],16) in range(0x208,0x20c)}
    assert writes == {base+4*i for base in (0xe6e2,0x292da,0x29812,0x2db76,0x31248,0x37644)
                      for i in range(4)}
    assert not writes & peers
    gates = chain.fresh.solo_adc_idle.FRESH | {0xe610:0xe61e}
    for positive in (False,True):
        choices = gates | {0xe716:0xe718 if positive else 0xe780}
        view = nx.subgraph_view(g,filter_edge=lambda u,v:u[0]!=0xe7a4 and choices.get(u[0],v[0])==v[0])
        entry = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
        end, = [u for u in entry if not entry[u]]
        assert end[0]==0xe7a4 and nx.is_directed_acyclic_graph(entry)
        # Both diamonds reconverge in one identical CFG state before
        # any admission. All subsequent prefixes and returns share it.
        timings=[]
        for path in nx.all_simple_paths(entry,start,end):
            pcs = {u[0] for u in path}
            assert {0xe796,0xe7a0,0xe792} <= pcs
            t=10+sum(map(cycles,path,path[1:]))
            timings.append((t,0xe6da in pcs,0xe79c in pcs))
        assert tuple(max(t for t,a,b in timings if not (a and fit or b and clear))
                     for fit,clear in ((0,0),(1,0),(0,1),(1,1))) == (
                         (204,201,202,199) if positive else (172,169,170,167))

    reduced = nx.subgraph_view(g,filter_edge=lambda u,v:dms.axes.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(reduced.subgraph(nx.descendants(reduced,start)|{start}))
    mask = irq['admission_blocked_states'](g,ins)
    node = partial(dms.retire.node,h)
    old = node(0xec26)
    # Reuse the split in solo_tx_cmp_wait. Only its 625-clock homed
    # negative path needs a new restriction. Require BOTH comparisons.
    choices = {0x30f26:0x30f4a,0xe816:0xe822,0xec3c:0xec3e,0xeca2:0xeca6,
               0xecce:0xecd0,0x1fdfe:0x1fe02,0x30ffc:0x30ffe,0x28432:0x28434,
               0x1fe08:0x1fe0a,0x31052:0x3105c,0x28410:0x28412}
    def price(origin,rule,avoid):
        @cache
        def walk(u):
            if not h[u]:
                assert ins[u[0]][1]=='reti'
                return 5
            return max((cycles(u,v)+t for v in h[u] if v in mask and v[0] not in avoid
                        and rule.get(u[0],v[0])==v[0] and (t:=walk(v)) is not None),default=None)
        return walk(origin)
    sticky = ({0xe858:0xe85a},{0xe862:0xe866})
    def bound(origin,rule,avoid):
        return max(price(origin,rule|s,avoid) for s in sticky)
    assert bound(old,choices,{0xebf0}) == 625
    assert all(bound(old,choices,{0xebf0,p})<=624 for p in (0x31044,0x28412))
    assert bound(node(0xe7f6),{0xe816:0xe822},set()) == 501
    # Before the AGE retry the earlier work proved the zero slot
    # correction return. Its large split thus keeps at least 32768.
    data,_ = retry.bounds(g,start,ins,irq)
    assert data['no_split']==(382,375,377) and data['sticky']==(386,386,381)
    assert data['E']==(271,283,285)
    assert [op(p) for p in (0xe818,0xe81a,0xe81c,0xe81e,0xe820)]==[
        ('mov','r8, r1'),('ldi','r18, 0x80'),('mov','r9, r18'),
        ('mov','r10, r1'),('mov','r11, r1')]
    for p in (0x31014,0x2dc8c):
        states=[u for u in h if u[0]==p]
        assert states and all(not writes & {v[0] for v in nx.descendants(h,u)} for u in states)
    print('REENTRY_CLOCK_TIMER',5,'controls',flush=True)
    return writes


def foreground(writes,ins,labels,contexts,closed,sites,cost,target,cumulative):
    nodes=[(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    assert len(nodes)==107545 and not writes & {p for p,_,_ in nodes}
    @cache
    def clean(key):
        if key not in closed:
            return True
        c=contexts[key]
        return all(u[0][0]!=0x2741c and clean(c['calls'].get(u)) for u in c['graph'])
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes) and limit==7
        work={i for i,(p,k,on) in enumerate(nodes) if on and p in FIRST}
        assert {nodes[i][0] for i in work}==FIRST
        seen=set()
        while work:
            i=work.pop()
            if i in seen:
                continue
            seen.add(i)
            p,k,_=nodes[i]
            assert p!=0x2741c and clean(k)
            work.update(j for j in edges[i] if blocked[j])
        print('REENTRY_CLOCK_FG',len(seen),flush=True)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)


def profiles(original,row,active,returns,pending,gap,*,kind,first_zero_gap=None):
    assert first_zero_gap is None and active[0]==172 and pending[0]==204
    for seq in original(row,active,returns,pending,gap):
        for i,(f,t) in enumerate(zip(row,seq,strict=True)):
            if f==t:
                continue
            # Before the first new call all foreground bounds coincide.
            # It contributes to every subsequent time, even after RETI.
            assert t-f in (172,204)
            cut = 4 if kind=='retry' else 1 if kind=='wait' else 2 if not i and t-f==172 else 0
            seq = seq[:i]+tuple(x-cut for x in seq[i:])
            break
        yield seq


def qualify(name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    assert (costs[0xec26],costs[0xec24])==({0:625},{1:626})
    assert (costs[0x2d216],costs[0xe7a8],costs[0xe7f6])==({0:386},{1:561,2:563},{0:505})
    rest=dict(pairs)
    for kind,pcs,entry in (('wait',WAIT,(short,{})),('retry',RETRY,fresh),('zero',{0xe7f6},fresh)):
        group={k:b for k,b in pairs.items() if k[0] in pcs and (kind!='zero' or k[1] in FIRST)}
        if not group:
            continue
        curves=table | adjusted if kind=='wait' else table
        with patch.object(chain,'walks',partial(profiles,chain.walks,kind=kind)):
            result=chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                   allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        for k,b in group.items():
            rest.pop(k)
            if result.get(k,0) & b:
                rest[k]=result[k] & b
    assert all(not b & ~pairs[k] for k,b in rest.items())
    print('REENTRY_CLOCK',name,tx,first,chain.counts(rest),sum(b.bit_count() for b in rest.values()),
          [(hex(p),hex(q)) for p,q in sorted(pairs.keys()-rest.keys())],'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    def capture(*args):
        timer(*args,archive)
        return old_t(*args)
    def fg(curves,*args):
        writes={p+4*i for p in (0xe6e2,0x292da,0x29812,0x2db76,0x31248,0x37644) for i in range(4)}
        foreground(writes,*args)
        return old_f(curves,*args)
    with patch.object(dms.moving,'timer',capture),patch.object(dms.moving,'foreground',fg):
        prior.run(root,observer,archive,follow=partial(qualify,follow=follow))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
