"""X44. Do not count a Timer1 and its mandatory nested competitor twice."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_ackgap as gap, wait_live as live

pair,clock = gap.pair,gap.column
GATE = {0xe602:0xe608,0xe610:0xe61e,0xe638:0xe63a}
SPAN = 608


def prefix(g,start,blocked,gates):
    """Stop at the first open instruction, or an ungated exit."""
    edges = {}
    pending = [start]
    while pending:
        u = pending.pop()
        if u in edges:
            continue
        edges[u] = []
        if u in blocked:
            edges[u] = [v for v in g[u] if gates.get(u[0],v[0])==v[0]]
            assert edges[u] or not g[u]
            pending.extend(edges[u])
    assert nx.is_directed_acyclic_graph(nx.DiGraph(edges))
    return set(edges),{u for u,row in edges.items() if not row}


def gate(g,start,ins,irq):
    blocked = irq['admission_blocked_states'](g,ins)
    for pc,op in zip(GATE,('breq','brcc','brne'),strict=True):
        assert ins[pc][1]==op
        if pc!=0xe638:
            assert irq['target'](ins[pc][2])==GATE[pc]
    assert [ins[t][1] for t in (0xe7a0,0xe7a2,0xe7a4)]==['sei','nop','nop']
    visited,exits = prefix(g,start,blocked,GATE)
    assert len(visited)==190 and set(GATE)<={u[0] for u in visited}
    assert exits==visited-blocked
    final, = exits
    assert final[:2]==(0xe7a4,())
    first, = g.pred[final]
    assert first[0]==0xe7a2
    assert [u[0] for u in g.pred[first]]==[0xe7a0]
    # The pending TX must remain enabled through the first opportunity.
    # Stack operations are covered by the same valid stack premise as the parser.
    stores = set()
    for pc,*_ in visited:
        _,op,arg = ins[pc]
        assert op not in ('st','std','out','sbi','cbi','xch','las','lac','lat','spm')
        if op=='sts':
            stores.add(int(arg.split(',')[0],0))
    assert stores=={0x6f,0x88,0x89,0x438,0x439,0x43b,0x43c,0x6ad,
                    *range(0x208,0x20d),*range(0x4ff,0x503)}
    assert stores.isdisjoint({gap.tx.A,gap.tx.B,gap.tx.UDR,gap.tx.HEAD,gap.tx.TAIL})
    # Either the terminal branch or the motion fence permits a closed return.
    for pc in (0xe610,0xe638):
        _,other = prefix(g,start,blocked,{a:b for a,b in GATE.items() if a!=pc})
        assert any(p==0xe6a2 for p,*_ in other)
    return dict(states=len(visited),first=0xe7a4,stores=sorted(stores))


def graph(args):
    checked = []
    original = live.entry.linked
    def inspect(g,start,ins,irq):
        checked.append(gate(g,start,ins,irq))
        return original(g,start,ins,irq)
    with patch.object(live.entry,'linked',inspect):
        _,pcs = live.linked(*args)
    result, = checked
    return result,pcs


def direct(own,writes,mode='mixed'):
    """Keep the original time bound. Count at most one point per non-Timer1 IRQ."""
    wall,total = clock.bound(own,writes,mode)
    other = (1+int(mode=='mixed')+wall//2470 + 2+wall//4096 +
             2+wall//16384 + 4+wall//640)
    assert total-other==2+wall//3001
    return wall,total,other


def costs(points,upper):
    """Minimum writes with and without the opening, including sensitivity."""
    if type(upper) is not int or upper<clock.FRAME or any(t<=clock.FRAME or t>=upper for t in points):
        raise ValueError('Bad projection')
    missed = gap.ack.missed(points,6,SPAN)
    cuts = []
    for k,m in enumerate(missed):
        wall,total,other = direct(upper,k)
        # When even all services fall short, no exception count can help.
        cuts.append(max(0,m-other) if m<=total else None)
    return cuts,(missed[6],wall,total,other)


def minimum(rows,exceptions):
    if type(exceptions) is not int or exceptions<0:
        raise ValueError('Bad exception count')
    def edge(cuts):
        return next((k for k,d in enumerate(cuts) if d is not None and d<=exceptions),7)
    return gap.minimum({key:edge(cuts) for key,cuts in rows.items()})


def evaluate(root,inputs):
    # Reuse the complete fragment executions, alternative paths and original
    # accounting. Check the original partition result independently at every line.
    required = gap.required
    entries = []
    def visit(points,upper):
        entries.append(costs(points,upper))
        return required(points,upper)
    with patch.object(gap,'required',visit):
        base = gap.evaluate(root,inputs)
    assert base['chunks']==len(entries)==363 and clock.SPAN[0]==SPAN
    assert gap.PRICES[1]==(SPAN,'mixed')
    digest = sha256(json.dumps(entries,separators=(',',':')).encode()).hexdigest()
    rows,it,result = {},iter(entries),{}
    for line in gap.LINES:
        for j in (range(1,gap.SIZE+1) if line==gap.LINES.start else (gap.SIZE,)):
            for i in range(j):
                rows[i,j],prices = next(it)
                if i==0 and j==gap.SIZE:
                    full = prices
        old = minimum(rows,10**6)
        assert old==base['lines'][line]['writes'][1]
        now = minimum(rows,0)
        assert now[0]==7
        limits = sorted({v for r in rows.values() for v in r if v})
        first = next((v for v in limits if minimum(rows,v)[0]<7),None)
        if first is not None:
            assert minimum(rows,first-1)[0]==7
        result[line] = dict(fullWithSix=full,old=old,regular=now,firstOpen=first,
                            control=minimum(rows,first) if first is not None else None)
    assert next(it,None) is None
    assert [r['firstOpen'] for r in result.values()]==[None]*4+[17,24]
    assert all(result[i]['control']==(6,(5,11,17,22)) for i in (20,21))
    assert result[20]['fullWithSix']==(283,110221,296,258)
    assert result[21]['fullWithSix']==(290,110231,296,258)
    return dict(lines=result,chunks=len(entries),partitions=base['partitions'],
                prices=digest,priorPrices=base['budgetHash'])


def check(root,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Need assertions, four images and 1 to 4 workers')
    root,*paths = (Path(p).resolve() for p in (root,*paths))
    for name,pin in (('HAL','854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5'),
                     ('GCodeInput','eb7d608335c37f49ddac074bbf4e61f9244dfcdbdea1f8e25070f9b7448fe3b5'),
                     ('UsbSerial','15a89b0fb674f4eeec3dfa03201947f51d89a97ff2ab6a6880647c7333b5deb9')):
        gap.tx.w.verify(root/'Repetier'/(name+'.cpp'),pin)
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {gap.PUMP,gap.READ,gap.HEAD,gap.STORE,0xd4c0,0x10292,0xf66a}<=set(pcs)
    with ProcessPoolExecutor(jobs) as pool:
        results = list(pool.map(graph,[(root,paths[0],i,p) for i,p in enumerate(paths)]))
    pair.bind(paths)
    assert len(results)==4 and all(v==results[0] for v in results)
    proof,sites = results[0]
    return dict(builds=list(pair.ORDER),graphAddresses=len(sites),prefix=proof,perImage=per,
                distinctFetchedAddresses=len(pcs),conditional=True,prepared=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
