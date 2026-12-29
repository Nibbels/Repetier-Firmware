"""X44 #2995, first TX while UDR was initially busy. See late.md.
python3 -B joint/late.py SOURCE_1b16d032 2995.zip CHECKPOINT.rx
"""
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_cache as cache
import solo_auto_heat as heat
import solo_tx_prices as prices
from joint import txready as ready

BRANCH, LONG, END = 0xe8f4,0xe8f6,0xe802
POP = 0x2ca4e
TEST = (0x31478,0x3147c)
LOADS = {0x3142e:2000,0x314b2:1280,0x2d23a:1000,0x2d108:1000,0x2cf0c:1000}


def op(ins,p):
    return ins[p][1],ins[p][2].split(';')[0].strip().lower()


def cycles(ins,irq,u,v):
    """Lower costs independent of the upper graph, including a merged branch."""
    width,name,arg = ins[u[0]]
    after = u[0]+width
    if name.startswith('br'):
        assert v[0] in (after,irq['target'](arg))
        return 1 if v[0]==after else 2
    if name in ('cpse','sbrc','sbrs','sbis','sbic'):
        assert v[0] in (after,after+ins[after][0])
        return 1+(v[0]-after)//2
    if name in ('call','ret','reti'):
        return 5
    if name=='rcall':
        return 4
    if name in ('jmp','lpm'):
        return 3
    if name in ('adiw','sbiw','mul','sbi','cbi','rjmp','ld','ldd','lds','st','std','sts','push','pop'):
        return 2
    return 1


def transmitter(ins,irq):
    def writes(addr):
        return {p for p in ins if ins[p][1]=='sts' and op(ins,p)[1].split(',')[0]==addr}
    assert writes('0x00c6')=={0x29f3c}
    assert writes('0x00c1')=={0x29f18,0x2a040,0x2a0c8,0x35aa2}
    assert op(ins,0x35aa2)==('sts','0x00c1, r1')
    # Both foreground routines OR only UDRIE into an observed disabled
    # value. They cannot write the data register or disable the interrupt.
    for p in (0x2a02e,0x2a0b6):
        assert [op(ins,p+d) for d in (0,4,8,12,16,18)]==[
            ('lds','r24, 0x00c1'),('sbrc','r24, 5'),('lds','r18, 0x066b'),
            ('cp','r25, r18'),('ori','r24, 0x20'),('sts','0x00c1, r24')]
        assert [ins[p+d][1] for d in (6,14)]==['rjmp','breq']
    assert [op(ins,p) for p in (0x2a0ce,0x2a0d0,0x2a0d2,0x2a108,0x2a10a)]==[
        ('ldi','r30, 0xc1'),('ldi','r31, 0x00'),('st','z, r1'),
        ('ldi','r24, 0x98'),('st','z, r24')]
    assert [op(ins,p) for p in (0x29f12,0x29f16,0x29f18)]==[
        ('lds','r24, 0x00c1'),('andi','r24, 0xdf'),('sts','0x00c1, r24')]
    # Count from the first instruction, excluding hardware dispatch.
    assert op(ins,0x29f0e)==('cpse','r24, r25')
    assert irq['target'](ins[0x29f10][2])==0x29f32
    assert op(ins,0x29f3c)==('sts','0x00c6, r25')
    assert op(ins,0x29f4c)==('sbrs','r25, 7')
    assert irq['target'](ins[0x29f4e][2])==0x29f1c
    def charge(*regions):
        return sum(irq['cost'](ins[p][1]) for lo,hi in regions for p in ins if lo<=p<hi)
    until = charge((0x29ef0,0x29f0e),(0x29f10,0x29f12),(0x29f32,0x29f40))+1
    after = charge((0x29f40,0x29f4c),(0x29f4e,0x29f50),(0x29f1c,0x29f32))+1
    assert (until,after)==(34,32) and 8+until+after==74
    return until,after


def short_returns(h,ins,irq):
    """Discard a return only if its value reaches e8f4 intact and is short."""
    def follow(u):
        path = [u]
        while len(h[u])==1:
            u, = h[u]
            path.append(u)
        return [v[0] for v in path]
    assert [op(ins,p) for p in range(0xe8e4,0xe8f4,2)]==[
        ('movw','r12, r22'),('movw','r14, r24'),('ldi','r20, 0xb8'),('cp','r12, r20'),
        ('ldi','r20, 0x0b'),('cpc','r13, r20'),('cpc','r14, r1'),('cpc','r15, r1')]
    assert ins[BRANCH][1]=='brcs' and irq['target'](ins[BRANCH][2])==0xe8f8
    assert {u[0] for v in h if v[0]==LONG for u in h.pred[v]}=={BRANCH}
    # e802 is also a join. Only the enabled TX states matter here.
    assert {u[0] for v in h if v[0]==END and v[-1] for u in h.pred[v]}=={LONG}
    removed = {u for u in h if u[0] in LOADS and u[1]==(0xe8d0,)}
    assert {u[0] for u in removed}==LOADS.keys()
    for u in removed:
        n = LOADS[u[0]]
        path = follow(u)
        assert [op(ins,p) for p in path[:4]]==[
            ('ldi',f'r{i+22}, 0x{v:02x}') for i,v in enumerate(n.to_bytes(4,'little'))]
        assert n<3000 and path[-10:]==[0xe8d0,*range(0xe8e4,0xe8f6,2)]
        for p in path[4:-10]:
            name,arg = op(ins,p)
            assert name in ('rjmp','ret') or name=='pop' and arg not in ('r22','r23','r24','r25')
    # The zero return of the interval calculation also forces the 1000
    # exit, but only in the call context returning to 2d9c0.
    zeros = {u for u in h if u[0]==0x2ccb4 and u[1]==(0xe8d0,0x2d9c0)}
    assert len(zeros)==5
    for u in zeros:
        path = follow(u)
        assert [op(ins,p) for p in path[:3]]==[
            ('ldi','r22, 0x00'),('ldi','r23, 0x00'),('movw','r24, r22')]
        assert all(ins[p][1]=='pop' and op(ins,p)[1] not in ('r22','r23','r24','r25')
                   for p in path[3:-8])
        assert path[-8:]==[0x2ccd6,0x2d9c0,0x2d9c4,*range(0x2d9c8,0x2d9d2,2)]
    assert [ins[p][1] for p in (0x2ccd6,0x2d9c0,0x2d9c4,0x2d9d0)]==['ret','sts','sts','breq']
    assert [op(ins,p) for p in range(0x2d9c8,0x2d9d0,2)]==[
        ('cpc' if i else 'cp',f'r{i+22}, r1') for i in range(4)]
    assert irq['target'](ins[0x2d9d0][2])==0x2d9d4
    rest = nx.subgraph_view(h,filter_node=lambda u:u not in removed)
    for u in rest:
        if u[0]==0x2d9d4:
            assert not any(v[0]==BRANCH for v in nx.descendants(rest,u))
    return removed,zeros


def preceding(h,blocked,lower,goals,n):
    """Go back to the nth previous mandatory opening in every call context."""
    todo = [(u,0,0) for u in goals if u in lower]
    seen = {}
    while todo:
        v,count,time = todo.pop()
        assert v[0]!=ready.adc.ARM
        if seen.get((v,count),-1)>=time:
            continue
        seen[v,count] = time
        if count<n:
            assert v[0]!=ready.ENTRY
            todo.extend((u,count+(u not in blocked),time+h[u][v]['hi'])
                        for u in h.pred[v] if u in lower)
    line = [(lower[v],ticks) for (v,k),ticks in seen.items() if k==n]
    return min(d for d,_ in line),max(t for _,t in line)


def congestion(own):
    # One carry each for B and O plus up to one new release each.
    # Three older R plus at most five completions. No A rearm.
    limit = own+2*233+2*850+2*87+(3+5)*82
    assert limit < min(2*2470,4096,16384,5*640)
    assert 2+2+2+3+5==14
    return limit


def prefix(g,start,ins,irq,*_):
    from pwm_sample_state import edge_cycles
    until,after = transmitter(ins,irq)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:ready.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    first, = (u for u in h if u[0]==ready.ENTRY)
    for u,v in h.edges:
        lo = cycles(ins,irq,u,v)
        hi = edge_cycles(ins,irq['cost'],irq['target'],u,v)
        assert 1<=lo<=hi
        h[u][v].update(lo=lo,hi=hi)
    early = nx.shortest_path_length(h,start,first,weight='lo')
    regular = nx.subgraph_view(h,filter_node=lambda u:u[0] not in (0xe62e,0xe6c0))
    updated = nx.shortest_path_length(regular,start,first,weight='lo')
    assert (early,updated)==(118,157)
    assert (640-early-until-after,640-early-after,640-updated-after)==(456,490,451)
    removed,zeros = short_returns(h,ins,irq)
    drop = removed|zeros
    late = nx.subgraph_view(h,filter_node=lambda u:u not in drop)
    low = nx.single_source_dijkstra_path_length(late,first,weight='lo')
    goals = [u for u in late if u[-1] and u[0]==BRANCH]
    assert min(low[u] for u in goals if u in low)==487
    assert preceding(late,blocked,low,goals,8)==(479,8)
    assert preceding(late,blocked,low,goals,14)==(464,23)
    assert preceding(late,blocked,low,goals,15)==(462,25)
    assert congestion(25)==3021
    # Keep the short-branch control and the fast zero-return control
    # separate. Without either restriction the 462-clock argument fails.
    for deny,bound in ((set(),155),(removed,437)):
        relaxed = nx.subgraph_view(h,filter_node=lambda u:u not in deny)
        dist = nx.single_source_dijkstra_path_length(relaxed,first,weight='lo')
        assert min(dist[u] for u in goals if u in dist)==bound
    handoff(h,first,blocked)
    print('LATE_TX',early,updated,until,after,'offer',462,166,145,flush=True)


def handoff(h,first,blocked):
    low = nx.single_source_dijkstra_path_length(h,first,weight='lo')
    groups = {8:[],10:[],15:[]}
    longest = {8:0,10:0}
    for v in h:
        if v[0] not in (*TEST,POP) or not v[-1]:
            continue
        n = 8 if v[1][-1]==0x2d23a else 15 if v[0]==POP else 10
        groups[n].append(preceding(h,blocked,low,[v],n))
        if n!=15:
            # From the initial clean B/O/R state. Bound every prefix
            # by the longest path all the way to the candidate.
            span = (nx.ancestors(h,v)&low.keys()) | {v}
            assert all(u[0]!=ready.adc.ARM for u in span)
            longest[n] = max(longest[n],nx.dag_longest_path_length(h.subgraph(span),weight='hi'))
    assert sorted(groups[15])==[(252,31),(283,26),(285,58)]
    assert congestion(58)==3054
    assert groups[8]==[(166,13)]
    assert sorted(groups[10])==[(145,24),(147,24),(197,32),(202,29)]
    assert longest=={8:988,10:1124}
    # The joint B/O cap is 850 for a clean start up to 4031 clocks.
    # Otherwise count one B and one O independently. This latter bound
    # also suffices for the ten-opening case.
    assert 988+233+850+4*82 < min(2470,1+4*640) and 1+2+4==7
    assert 1124+2*233+850+87+5*82 < min(2*2470,4096,1+5*640) and 2+2+5==9


def check(case,split):
    """Report separate sufficient classes on the supplied remaining masks."""
    if not __debug__:
        raise RuntimeError('Assertions required')
    _,tx,first,pairs = case[:4]
    assert first==1 and tx in (74,84)
    # The short path at e8f4 still permits the TX. Retain all of its
    # original clocks, foreground profiles and Timer1 reentry choices.
    assert case[10][BRANCH]=={1:109,2:502}
    short = (*case[:10],{BRANCH:{1:109}},*case[11:])
    for key in pairs:
        if key[0]==BRANCH:
            assert not heat.rectangles(short,key,split,verify=True)
    table = []
    eligible = set()
    for offer,sites in ((462,(BRANCH,LONG,END)),(166,(POP,)),(145,TEST)):
        eligible.update(sites)
        kept = [bits for (p,q),bits in pairs.items() if p not in eligible]
        table.append(dict(offerBy=offer,cleanBOR=offer!=462,
                          excludedSites=[hex(p) for p in sorted(eligible)],
                          open=[len(kept),sum(b.bit_count() for b in kept)]))
    return dict(firstTX=True,releaseProof=False,conditions=table)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    root,archive,checkpoint = (Path(s).resolve() for s in sys.argv[1:])
    prices.linked(archive)
    ready.phase.run(root,archive,follow=prefix)
    cases,split = cache.load(checkpoint)
    for k,case in sorted(cases.items()):
        if k[2]==1:
            print('LATE_CHECKPOINT',k,check(case,split))
