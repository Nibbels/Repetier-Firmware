"""X44 #2995, regular Timer1 entry versus a new foreground terminal state.

Same three inputs as solo_tx_fg_lease. Only within the existing fresh
entry class. Terminal Timer1 handlers outside this class remain open.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import solo_tx_fg_lease as lease

chain,dms = lease.chain,lease.dms
# Consecutive open instructions before the CLI. Keep preceding RX and
# Timer1 selections, including immediate pending compares, unrestricted.
PREFIX = {0x1168a:(0x11684,0x11688),0x246d0:(0x246cc,0x246ce),0x27812:(0x2780e,0x27810),
          0x33072:(0x33070,),0x27744:(0x27740,0x27742)}
LEVEL = {p:len(seq)-i for cli,seq in PREFIX.items() for i,p in enumerate((*seq,cli))}
TRIP = {0x116a0,0x246e6,0x246f2,0x27830,0x3307e,0x27754,0x27782}
KILL = {0x116a8,0x246fa,0x2783c,0x3308c,0x2775c}
DIRECT = {0xe7f6,0xe802,0xe8f8,0xec26,0x28454,0x2d216,0x3147c}


def validate(g,start,ins,irq):
    op = lambda pc: dms.axes.op(ins,pc)
    stores = {pc for pc in ins if ins[pc][1]=='sts' and op(pc)[1].startswith('0x0aa2,')}
    assert stores==TRIP|{0x7132,0x3264e,0x32872}
    for pc,value in ((0x7132,2),(0x116a0,7),(0x246e6,2),(0x246f2,1),(0x27754,4),
                     (0x27782,4),(0x27830,3),(0x3264e,10),(0x32872,9),(0x3307e,8)):
        reg = 'r25' if pc==0x3264e else 'r24'
        assert op(pc)==('sts','0x0aa2, '+reg) and op(pc-2)==('ldi',f'{reg}, 0x{value:02x}')
    for pc,value in ((0x2787a,5),(0x27888,6)):
        assert op(pc)==('ldi',f'r24, 0x{value:02x}')
        assert ins[pc+2][1]=='rjmp' and irq['target'](ins[pc+2][2])==0x27830
    assert [op(p) for p in (0xe608,0xe60c,0xe60e,0xe632,0xe636)]==[
        ('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06'),
        ('lds','r24, 0x0aa2'),('and','r24, r24')]
    assert ins[0xe610][1]=='brcc' and irq['target'](ins[0xe610][2])==0xe61e
    assert ins[0xe638][1]=='brne' and irq['target'](ins[0xe638][2])==0xe63c
    assert chain.fresh.solo_adc_idle.FRESH[0xe638]==0xe63a
    # Zero and positive waiting-time entries both pass these gates.
    gates = {0xe610:0xe61e,0xe638:0xe63a}
    graph = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    stop = dms.retire.node(g,0xe6fe)
    before = (nx.descendants(graph,start)&nx.ancestors(graph,stop))|{start,stop}
    assert not {u[0] for u in before}&stores
    for pc in (0xe608,0xe610,0xe632,0xe638):
        assert not nx.has_path(nx.restricted_view(graph,[u for u in before if u[0]==pc],[]),start,stop)
    assert not any(u[-1] for u in before)

    # Count even states that show I=1 during delayed admission. There
    # are none between the resumed CLI and a zero-opening RETI.
    moving = dms.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:moving.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    sites = {u for u in h if u[-1] and u[0] in DIRECT and
             any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    assert {u[0] for u in sites} == DIRECT and all(op(p)==('cli','') for p in DIRECT)
    sub = nx.subgraph_view(h,filter_edge=lambda u,v:v in blocked)
    rets = {u for u in h if ins[u[0]][1]=='reti'}
    leads = set(nx.multi_source_dijkstra_path_length(sub.reverse(copy=False),rets))
    for u in sites:
        assert not any(v[-1] for v in nx.descendants(sub,u) & leads)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    from pwm_sample_state import edge_cycles
    op = lambda pc: dms.axes.op(ins,pc)
    assert [op(p) for p in (0x1ec68,0x1ec6c,0x1ec6e)]==[
        ('lds','r18, 0x006e'),('andi','r18, 0xfd'),('sts','0x006e, r18')]
    for pc in TRIP|{0x7132,0x3264e,0x32872,0x2787c,0x2788a}:
        earlier = {v[0][0] for c in contexts.values() for u in c['graph'] if u[0][0]==pc
                   for v in c['graph'].pred[u]}
        assert earlier == ({0x2782e,0x2787c,0x2788a} if pc==0x27830 else {pc-2})
    for key,pc in (((0x246ba,0),0x1eca0),((0x1ec84,0),0x1eca0),((0x1ec1e,0),0x1ec6e)):
        c = contexts[key]
        h = c['graph']
        assert key in closed and not any(u[1] for u in h)
        gate, = (u for u in h if u[0][0]==pc)
        assert not any(not h[u] for u in nx.descendants(nx.restricted_view(h,[gate],[]),c['entry']))
        if pc==0x1eca0:
            assert c['calls'][gate]==(0x1ec1e,0)
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    for p in KILL:
        assert {k for pc,k,on in nodes if pc==p}=={(0x1ec84 if p==0x3308c else 0x246ba,0)}
    source = []
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        source.append((edges,blocked))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    (edges,blocked),=source
    starts = {p:[i for i,(pc,_,on) in enumerate(nodes) if pc==p and on] for p in LEVEL}
    for cli,seq in PREFIX.items():
        assert op(cli)==('cli','') and starts[cli]
        for p,q in zip(seq,(*seq[1:],cli)):
            for i in starts[p]:
                assert not blocked[i] and len(edges[i])==1 and nodes[next(iter(edges[i]))][0]==q
    assert all(not blocked[i] for p in PREFIX for i in starts[p])
    reached = set()
    @cache
    def before(i,tripped):
        pc,_,_ = nodes[i]
        if pc in TRIP:
            reached.add(pc)
            tripped=True
        if pc in KILL:
            assert tripped
        for j in edges[i]:
            if blocked[j]:
                before(j,tripped)
    for p in PREFIX:
        for i in starts[p]:
            before(i,False)
    assert reached==TRIP

    # Complementary case: avoid the selected events only inside this
    # first mask. Keep later calls and even further faults in full.
    def avoid(stop):
        @cache
        def walk(i,k,index):
            pc,child,_ = nodes[i]
            if not k and not blocked[i]:
                return 0
            if index==0 and pc in stop:
                return None
            n = int(not blocked[i])
            tails = [edge_cycles(ins,cost,target,(pc,),(nodes[j][0],))+t
                     for j in edges[i] if (t:=walk(j,k-n,index-int(not blocked[j]))) is not None]
            if not edges[i]:
                tails = [cost(ins[pc][1])]
            if tails:
                return closed.get(child,0)+4*(pc in sites)+max(tails)

        result = {}
        for p,ii in starts.items():
            row=[]
            for k in range(1,8):
                r = [t for i in ii if (t:=walk(i,k,LEVEL[p])) is not None]
                if not r:
                    break
                row.append(max(r))
            if len(row)==7:
                result[p]=tuple(row)
            else:
                assert len(row)==LEVEL[p]
        return result
    no_terminal,no_cut = avoid(TRIP),avoid(KILL)
    print('FG_TERMINAL_ROWS',[(hex(p),no_terminal.get(p),no_cut.get(p)) for p in PREFIX],flush=True)
    return no_terminal,no_cut


def limited(row,active,returns,pending,gap,*,limit,first_zero_gap=None):
    """As in chain.walks through the last pre-CLI open instruction."""
    assert first_zero_gap is None
    def follow(index,ticks,events,used):
        left=7-len(events)
        if not left:
            yield events
            return
        base=ticks+row[index]
        yield from follow(index+1,ticks,events+(base,),True)
        if index>=limit:
            return
        yield events+tuple(base+x for x in pending[:left])
        if used or row[index]>=gap:
            yield events+tuple(base+x for x in active[:left])
            for j,t in returns.items():
                if j<left:
                    prefix=events+tuple(base+x for x in active[:j])
                    yield from follow(index+1,ticks+t,prefix,False)
    yield from follow(0,0,(),False)


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    no_terminal,no_cut = proof
    assert set(LEVEL).isdisjoint(adjusted)
    rest = {k:b for k,b in remaining.items() if k[1] not in LEVEL}
    for cleared,entry in ((False,fresh),(True,(short,{}))):
        for p in LEVEL:
            seq = tuple(table[p])
            assert list(limited(seq,*entry,pending,gap,limit=7)) == list(chain.walks(seq,*entry,pending,gap))
        for level in range(3):
            pairs = {k:b for k,b in remaining.items()
                     if (k[0] in dms.NULL)==cleared and LEVEL.get(k[1])==level}
            if not pairs:
                continue
            def check(group,curves,earliest=first):
                return chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                    allowed=partial(dms.pref.allowed,tx=tx,earliest=earliest),prefixes=inside)
            def union(other):
                for k,v in other.items():
                    rest[k] = rest.get(k,0) | (v & pairs[k])
            def caps(shorter):
                return {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in shorter.items()}
            union(check({k:b for k,b in pairs.items() if k[1] in no_terminal},caps(no_terminal)))
            with patch.object(chain,'walks',partial(limited,limit=level)):
                direct = {k:b for k,b in pairs.items() if not level and k[0] in DIRECT and costs[k[0]].keys()=={0}}
                union(check({k:b for k,b in pairs.items() if k not in direct},table))
                if direct:
                    # No selection before the CLI on either side of the
                    # old RETI. A disarmed E cannot then precede RX.
                    union(check({k:b for k,b in direct.items() if k[1] in no_cut},caps(no_cut)))
                    union(check(direct,table,2531))
    print('FG_TERMINAL',name,tx,first,len(remaining),chain.counts(rest),
          sum(b.bit_count()for b in rest.values()),'releaseProof=False',flush=True)
    if (name,tx,first)==('broad',84,1):
        assert (len(remaining),chain.counts(rest))==(650,(602,75,412,58))
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    old_t,old_f = dms.moving.timer,dms.moving.foreground
    proofs = []
    def timer(*args):
        validate(*args)
        return old_t(*args)
    def fg(curves,*args):
        proofs.append(foreground(*args))
        return old_f(curves,*args)
    def check(*args):
        proof, = proofs
        qualify(proof,*args,follow=follow)
    with patch.object(dms.moving,'timer',timer),patch.object(dms.moving,'foreground',fg):
        lease.run(root,observer,archive,follow=check)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
