"""X44 #2995. Four grid transitions, including Advance carried into the first step."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrasterx as r, wait_rxn16span as span

j,s,w,p=r.j,r.s,r.w,r.p
NAMES=('old','new','quiet')


def expand(g,cuts):
    limits={}
    for part in nx.strongly_connected_components(g):
        if len(part)<2:
            continue
        edge,=((u,v) for u in part for v in g[u] if (u[0],v[0]) in cuts)
        budget=cuts[edge[0][0],edge[1][0]]['backedgeBudget']
        for u in part:
            limits[u]=edge,budget
    assert {(a[0],n) for (a,z),n in limits.values()}=={(0xddf8,14),(0x2cb86,5),(0x316ca,4),(0x3c2a8,32)}
    out=nx.DiGraph()
    todo=[(w.START,0)]
    def at(u,i):
        return u+(i,) if i else u
    while todo:
        u,i=todo.pop()
        edge,n=limits.get(u,(None,0))
        for v in g[u]:
            j=i+int(edge==(u,v)) if edge and limits.get(v)==limits[u] else 0
            # The loop first tests 33 reduced to 32. Its 32 backedges are
            # mandatory for the lower bound from Advance to the next X.
            if u[0]==0x3c2a8 and v[0]==0x3c2aa and i!=32:
                continue
            if j<=n:
                if at(v,j) not in out:
                    todo.append((v,j))
                out.add_edge(at(u,i),at(v,j))
    assert nx.is_directed_acyclic_graph(out)
    return out.subgraph(nx.ancestors(out,w.END)|{w.END}).copy()



def restrict(graph,kind,cuts):
    if kind not in NAMES:
        raise ValueError('Unknown raster transition')
    rules=j.gates('old' if kind=='quiet' else kind)
    del rules[0x317be]
    rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,
                  0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                  0x3168c:0x3168e,0x316aa:0x316ae,0x316d4:0x316d6})
    if kind=='quiet':
        rules[0x2ee86]=0x2eeae
    view=nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END}
    g=expand(h,cuts)
    points={u[0] for u in g}
    assert not points&{0x2d450,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2ca5e,0xd2c0,0x2cbaa,0x2aad0,0x2d132,0x2d166}
    assert {0x317c2,0x316ca,0x2cb86}<=points
    assert (0x2ee72 in points)==(kind!='quiet') and (0x2ee6a in points)==(kind=='new')
    for pc in (0x2d65e,0x2d694,0x2d960,0x2dc04,0x2cfa6,0x2d130,0x28454,0x2d1ac,
               0x2c7cc,0x2ceb2,0x3131c,0x3154e,0x2cc84,0x2cea0,0x2ce3a,0xe8f4):
        p.one(g,pc)
    for pc in (0x30dca,0x31354):
        assert len([u for u in g if u[0]==pc])==2
    return g


def measure(g,op,cost,kind):
    if kind!='quiet':
        curve=j.measure(g,op,cost,kind)
        return dict(**curve,minAfterRead=nx.shortest_path_length(
                    g,p.one(g,0x2ee12),w.END,weight='weight')+w.RETI-1)
    restore=s.RESTORE.copy()
    del restore[0x8b68]
    restore[0x30f04]=(0x30efc,28,True)
    with patch.object(s,'RESTORE',restore):
        low,up=s.windows(g,op)
    with patch.object(w,'guaranteed',return_value=low):
        curve=w.curves(g,op,cost)
    nx.set_edge_attributes(g,{(u,z):int(z in up) for u,z in g.edges},'admissions')
    slots=nx.dag_longest_path_length(g,weight='admissions')
    def stamp(pc,extra=0):
        v=p.one(g,pc)
        return [w.ADMIT+extra+n for n in (nx.shortest_path_length(g,w.START,v,weight='weight'),
                 nx.dag_longest_path_length(g.subgraph(nx.ancestors(g,v)|{v})))]
    def after(pc,extra=0):
        u=p.one(g,pc)
        return nx.dag_longest_path_length(g.subgraph(nx.descendants(g,u)|{u}))+w.RETI-extra
    stop=p.one(g,0xe802)
    assert stop in low and not up&nx.descendants(g,stop)
    return dict(**curve,slots=slots,head=stamp(0xe792,2)[1],x=stamp(0x2d65e),anchor=stamp(0x2d694),
                last=stamp(0xe802)[1],probe=stamp(0xe83c)[1],write=stamp(0xe854,2)[1],
                afterAnchor=after(0x2d694),afterProbe=after(0xe83c),afterWrite=after(0xe854,2))


def division(op):
    assert [op(pc) for pc in range(0x3c278,0x3c27c,2)]==[('ldi','r26, 0x21'),('mov','r1, r26')]
    assert op(0x3c282)==('rjmp','.+26') and op(0x3c294)==('brcs','.+8')
    assert op(0x3c2a6)==('dec','r1') and op(0x3c2a8)==('brne','.-38')
    for pc in range(0x3c27c,0x3c2a6,2):
        ins,arg=op(pc)
        assert ins in ('sub','movw','rjmp','adc','cp','cpc','brcs','sbc')
        assert arg.split(',')[0]!='r1'


def linked(root,archive,sources):
    img,graph,cuts,op,cost=r.prepare(root,archive,sources)
    division(op)
    assert op(0x2d130)==('rjmp','.+74') and op(0x316ca)==('brne','.-12')
    groups={}
    for kind in NAMES:
        g=restrict(graph,kind,cuts)
        groups[kind]=g,measure(g,op,cost,kind)
    r.validate(img,groups,cost,True)
    return {k:curve for k,(_,curve) in groups.items()}


def response(paths,front,heavy,overflow):
    prices=span.rx.costs(paths,front,True)
    pulse,off=(r.c.e.A[k][-1] for k in ('pulse','off'))
    assert (pulse,off)==(231,145)
    # A stop and another pulse may be closer than the normal separation.
    # A pulse and its successor are separated by the usual 2470 ticks.
    tx,rx=span.s.TX,span.v.RX
    a=max(heavy,overflow,tx,rx)+prices[0]
    b=max(overflow,tx,rx)+prices[2]+pulse+off+heavy
    o=max(tx,rx)+prices[3]+pulse+off+heavy+overflow
    if max(b,o)+pulse>=span.rx.GAP or b+o>=span.s.poll.GRID:
        raise ValueError('Possible third A or second B')
    return dict(compa=a,compb=b,overflow=o),prices


def separation(paths,delay):
    first=192+delay+231
    shortest=min(paths[k]['minAfterRead'] for k in ('old','new'))
    if first>=shortest:
        raise ValueError('The Advance pulse may still be pending at the next X')
    # The first pulse can have been served, yet its stop can be pending.
    # From the base credit allow a whole interval for that pending compare
    # to serve as the base pulse, plus another for its final off.
    sample,d,_=r.c.e.A['pulse']
    assert (sample,d)==(183,37)
    off=2*(sample+1+64*(d+1)+delay)+145
    gaps=[]
    for k,next_k in zip(r.BASE,r.BASE[1:]+(r.LAST+1,),strict=True):
        if next_k-1 in r.JOIN:
            next_k-=1
        gap=sum(r.period(m)+572-4 for m in range(k+1,next_k))
        if gap<=off+span.rx.GAP:
            raise ValueError('The previous COMPA may still affect the next group')
        gaps.append(gap)
    return dict(pulse=first,minimum=shortest,off=off,nearest=min(gaps))


def timing(paths,graph,initial,previous,grid,start):
    assert graph['motion']==r.trajectory() and previous['motion']==r.n.trajectory()
    assert start['earliestX1433']==initial['clock']['timer1']+previous['following'][0]
    assert previous['separation']['targets'][-1]==1433
    assert previous['separation']['gaps'][-1]>previous['separation']['off']+span.rx.GAP
    assert initial['through']==grid['through'] and initial['through']>start['earliestX1433']
    b,o=span.rx.hot.grid.calendar()
    heavy=max(t for _,_,t in b)
    overflow=max(t for _,_,t in o)
    assert (heavy,overflow)==(563,85)
    curves=[*paths.values(),*graph['paths'].values(),*previous['paths'].values()]
    service,prices=response(curves,initial['curve'],heavy,overflow)
    assert service==dict(compa=1118,compb=1582,overflow=1842)
    assert all(t['minimum']>5 and t['anchor'][0]>=572 for t in curves[:-len(previous['paths'])])
    lag=heavy+initial['curve'][0]+6
    wall=r.n.timer.service.service(max(t['full'] for t in curves),14700,True)
    lower=start['earliestX1433']
    flags={}
    for k in range(r.JOIN[0],r.LAST+1):
        if k in r.JOIN:
            flags[str(k)]=lower
            group=[paths[name] for name in (('old','new') if k in r.LEAD else ('quiet',))]
        else:
            group=[graph['paths'][r.name(k,d)] for d in (0,2)]
            if k-1 in r.LEAD:
                group.append(graph['paths']['held'])
        lower+=min(r.n.timer.interval(q,r.period(k),lag,wall)[0] for q in group)
    assert lower>initial['through']
    return dict(earliest=flags,excluded=lower,through=initial['through'],lag=lag,wall=wall,
                prices=prices,service=service,separation=separation(paths,service['compa']))


PINS={
    'RASTERX':'88eef9099accacb48ed54b6a58a920af0d57a5ef6d3810e0d4b4c7185417250f',
    **{k:span.PINS[k] for k in ('JOINCUT','N16','BRAKEGRID')},
    'N16SPAN':'b1abbf741c8afad6f6f495058bf4355416508855f1b6e7175292fef0ba7bd54e',
}


def run(root,archive,sources,*inputs):
    data=[span.s.load(k,f.read_bytes(),sha) for (k,sha),f in zip(PINS.items(),inputs,strict=True)]
    paths=linked(root,archive,sources)
    return dict(build=2995,paths=paths,cases=12*len(r.JOIN),conditional=True,releaseProof=False,
                physicalAcceptance=False,rxProof=False,**timing(paths,*data))


if __name__=='__main__':
    print('WAIT_RXRASTERJOIN',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
