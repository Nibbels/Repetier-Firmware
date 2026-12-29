"""X44. First TX already pending at e7a4. See txready.md for entry assumptions.
python3 -B joint/txready.py CHECKOUT_1b16d032 2995.zip 1431.zip checkedserial.json
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_grid as adc
import solo_tx_grid as grid
import solo_tx_phase as phase
import solo_tx_rearm as rearm

ENTRY, THIRD, STEP = 0xe7a4, 0xe7a8, 0x2d216
PRIOR = {THIRD:2, STEP:3, 0xe7f4:8, 0xec24:8, 0x31464:8, 0xe7f6:9, 0xec26:9,
         0x28454:9, 0x2ca4e:14, 0xe8f4:26, 0xe8f6:27, 0xe802:28,
         0x31478:31, 0x3147c:32}
GAP = 2470
EARLIEST = {THIRD:1385, STEP:1128}


def address(x):
    return int(x,16) if isinstance(x,str) else x


def residual(rows, earliest_t=1):
    """Filter byPair rows in the established class only. Preserve row format."""
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert earliest_t >= 1
    out = []
    for row in rows:
        pc, _, _, curve = row
        pc = address(pc)
        assert pc in PRIOR, hex(pc)
        if PRIOR[pc] < 8 and not any(a <= EARLIEST[pc] and t <= earliest_t for a,t in curve):
            out.append(row)
    return out


def bounds(own):
    """Induct on the first eight admissions, including any earlier optional ones."""
    # At t=0 (e7a4), TX is pending, B,O,R are not. If TX loses, A won.
    # No rearm or earlier autonomous A. Nominal B/O grid with warm sync.
    b = (739,850,808,808)
    both = set()
    parts = grid.geometry()
    for overflow in range(1,16385):
        delay = 1+(overflow+63)%4096
        k = (delay-overflow-64)//4096 % 4
        assert parts[k] & (1 << (overflow-1))
        if max(delay,overflow) < GAP:
            both.add((delay-overflow,b[k]+87))
    assert both == {(64,826)} and GAP < 4096
    foreign = max(*b,87,*(t for _,t in both))
    # Before admission i+1, the first i senior selections cost at
    # most A + (B and/or O) + four R. Prove these limits inductively
    # before charging another selection. A fifth R needs >= 2561.
    assert own == [0,1,2,203,1016,1027,1029,1030]
    for i,local in enumerate(own):
        t = local + (233 if i else 0) + (foreign if i>=2 else 0) + min(4,i)*82
        assert t < min(GAP,1+4*640)
    assert t == 2441 and 1+2+4 == 7
    # At the two shorter prefixes budget only the two actual slots
    # following A. A new enabled flag cannot open e7ba yet.
    one = max(*b,87,82)
    two = max(2*82,one+82,*(t for _,t in both))
    assert EARLIEST == {THIRD:GAP-(2+233+one),STEP:GAP-(177+233+two)}
    # Negative controls for using independent B and O maxima, or adding
    # an initial RX carry. The strict induction would no longer follow.
    assert GAP <= t+87 and GAP <= t+82


def prefix(g,start,ins,irq,*_):
    from pwm_sample_state import edge_cycles
    sites,arms = rearm.corridor(g,start,ins,irq)
    assert PRIOR.keys() <= sites and PRIOR.keys().isdisjoint(arms)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    def node(pc):
        v, = (u for u in h if u[0]==pc)
        return v
    def cost(u,v):
        return edge_cycles(ins,irq['cost'],irq['target'],u,v)
    first,third,step = map(node,(ENTRY,THIRD,STEP))
    assert [ins[p][1] for p in range(0xe7a0,0xe7aa,2)] == ['sei','nop','nop','nop','cli']
    assert all(set(h[node(p)]) == {node(p+2)} for p in range(0xe7a0,0xe7a8,2))
    assert node(0xe7a2) in blocked and not {first,node(0xe7a6),third} & blocked
    # Require that e7a4 actually lies on every path to the reported sites.
    avoid = nx.subgraph_view(h,filter_node=lambda u:u!=first)
    assert not {u[0] for u in nx.descendants(avoid,start)} & PRIOR.keys()
    dist = nx.single_source_dijkstra_path_length(h,first,weight=lambda u,v,d:int(u not in blocked))
    assert {p:min(n for u,n in dist.items() if u[0]==p and u[-1]) for p in PRIOR} == PRIOR
    assert min(n for u,n in dist.items() if u[0]==adc.ARM) == 34

    # Explore every path up to (and including) the eighth guaranteed
    # opening. Keep counts separate at joins. Optional openings after
    # SREG restores can only move the eighth actual service earlier.
    own = [0]*8
    seen = {}
    todo = [(first,0,0)]
    while todo:
        u,n,t = todo.pop()
        if seen.get((u,n),-1) >= t:
            continue
        seen[u,n] = t
        if u not in blocked:
            own[n] = max(own[n],t)
            n += 1
        if n < 8:
            todo.extend((v,n,t+cost(u,v)) for v in h[u])
    bounds(own)
    # e7ba gated by both OCIE0A and OCF0A. A ran at 0, so no
    # new enabled compare can be pending before the checked bound.
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    assert [op(p) for p in (0xe7aa,0xe7ae,0xe7b2,0xe7b6,0xe7b8,0xe7ba)] == [
        ('lds','r0, 0x006e'),('sbrs','r0, 1'),('sbis','0x15, 1'),
        ('sei',''),('nop',''),('cli','')]
    assert all(set(h.pred[node(p)]) == {node(q)} for p,q in
               [(0xe7ae,0xe7aa),(0xe7b2,0xe7ae),(0xe7b6,0xe7b2),
                (0xe7b8,0xe7b6),(0xe7ba,0xe7b8)])
    # Longer entries to STEP via ec24 already exceed the eight-slot cut.
    no_retry = nx.subgraph_view(h,filter_node=lambda u:u[0]!=0xe7ba and dist.get(u,8)<8)
    sub = no_retry.subgraph((nx.ancestors(no_retry,step) & nx.descendants(no_retry,first)) |
                            {first,step})
    # Count even optional openings here, except the mandatory delay after SEI.
    assert [u[0] for u in nx.topological_sort(sub)
            if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])] == [ENTRY,0xe7a6,THIRD,STEP]
    longest = {first:0}
    for v in nx.topological_sort(sub):
        if v != first:
            longest[v] = max(longest[u]+cost(u,v) for u in sub.pred[v])
    assert (longest[third],longest[step]) == (2,177)
    print('TX_READY',own,'A_at_least',EARLIEST,flush=True)


def models(path):
    reports = json.loads(path.read_text())['models']
    assert sha256(json.dumps(reports,sort_keys=True,separators=(',',':')).encode()).hexdigest() == (
        '2826ee12604529dcd223a130426e8c6aea08ec4937792838af0e93962e27e2f8')
    data = {tuple(m['model']):m['regular']['timerBounds']['byPair'] for m in reports}
    assert len(data)==12
    all_pairs = data['broad',84,1]
    assert {address(p) for p,q,n,c in all_pairs} == PRIOR.keys()
    for run in ('broad','recent'):
        for tx in (84,74):
            rows = data[run,tx,1]
            feasible = [r for r in rows if address(r[0]) in EARLIEST]
            bad = residual(rows)
            needed = {0xe438} | ({0x27812} if run=='broad' else set())
            assert [(address(p),address(q)) for p,q,n,c in bad] == [(STEP,q) for q in sorted(needed)]
            guard = (1092 if run=='broad' else 1075) - (84-tx)
            assert residual(rows,guard-1)==bad and residual(rows,guard)==bad[1:]
            print('TX_READY_CLASS',run,tx,len(rows),len(feasible),len(bad),guard,len(bad[1:]))
    return data


def run(root,archive,native,report):
    from joint import txring
    data = models(report)
    txring.check(archive,native,data)
    def analyze(g,start,ins,irq,*args):
        txring.marker.verify(ins,irq['target'])
        prefix(g,start,ins,irq,*args)
    phase.run(root,archive,follow=analyze)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
