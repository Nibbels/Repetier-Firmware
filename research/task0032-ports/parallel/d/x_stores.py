"""X44 #3002/#1438. Timer1 writes and five admissions without a new X edge."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import arm_current as arm, x_work, x_gap

# Regular entry, no fault, brake, direct move or pause.
REGULAR = {0xe602:0xe608, 0xe610:0xe61e, 0xe638:0xe63a, 0xe71c:0xe720,
           0xe724:0xe728, 0xe72e:0xe780, 0xe884:0xe8ae, 0xe8b2:0xe8b6,
           0xe8b6:0xe8ba, 0xe8c0:0xe8c2, 0xecec:0xecf0, 0xecf4:0xecf8}
# Active queued line, positive remaining count, valid epoch, queued DIR.
LINE = {0xebea:0xebec, 0xebf0:0xebf2, 0x31372:0x31374, 0x3143a:0x3143c,
        0x31440:0x31456, 0x3145c:0x3149c, 0x314a2:0x314a4, 0x2d228:0x2d22a,
        0x2d22e:0x2d244, 0x2dc28:0x2dc2c}
# Admit a due nominal Z step. If E capacity fails no E step may be due.
ADMIT = {0x2d278:0x2d27a, 0x2dc24:0x2dc28, 0x2dc6a:0x2dc6c}
RULES = REGULAR | LINE | ADMIT
CLOCKS = {0x35,0x43,0x44,0x45,0x46,0x47,0x48,0x61,0x64,0x6e}
INDIRECT = {0xdb60:('st','z, r1'), 0xdb62:('std','z+1, r1')}


def prefix(g, blocked, cost, rules, require_x=False):
    """Stop at admission five on every path. Keep the optional gate uncounted."""
    root = next(iter(g))
    view = arm.select(g,rules)
    if require_x:
        edges = [u for u in g if u[0]==0x2d5f8 and u[1]==(0xe8d0,)]
        view = view.subgraph(set().union(*(nx.ancestors(view,e) for e in edges)))
    # Expand the admission count before sorting. The fifth instruction
    # itself is included for the write audit but is not charged in time.
    graph = nx.DiGraph()
    todo = [(root,0)]
    opened = {}
    while todo:
        node = todo.pop()
        u,k = node
        if u not in blocked and u[0]!=0xe7ba:
            opened[node] = k
            k += 1
            if k==5:
                continue
        if not view[u]:
            raise ValueError(f'path ends at {u[0]:#x} with {k} admissions')
        for v in view[u]:
            target = (v,k)
            if target not in graph:
                todo.append(target)
            graph.add_edge(node,target,clocks=cost(u,v))
    sites = {}
    dist = {(root,0):arm.ENTRY}
    for node in nx.topological_sort(graph):
        if node in opened:
            key = opened[node], node[0][0]
            sites[key] = max(sites.get(key,0),dist[node])
        for v in graph[node]:
            dist[v] = max(dist.get(v,0),dist[node]+graph[node][v]['clocks'])
    slots = [max(t for (i,_),t in sites.items() if i==k) for k in range(5)]
    return graph, slots, sites


def op(ins,pc):
    _,name,args = ins[pc]
    return name,args.split(';')[0].strip().lower()


def writes(graph,ins):
    """Normalize SBI/CBI and OUT to data space. Stack accesses are separate."""
    pcs = {u[0] for u,_ in graph}
    indirect = {}
    targets = set()
    for pc in pcs:
        name,args = op(ins,pc)
        if name in ('sts','out','sbi','cbi'):
            addr = int(args.split(',')[0],0) + (0 if name=='sts' else 32)
            if 0xa35 <= addr <= 0xa45 or addr in CLOCKS:
                raise ValueError(f'write to {addr:#x} at {pc:#x}')
            targets.add(addr)
        elif name in ('st','std','lac','las','lat','xch'):
            if (name,args)!=INDIRECT.get(pc):
                raise ValueError(f'indirect store at {pc:#x}')
            indirect[pc] = (name,args)
    if indirect:
        if indirect!=INDIRECT or op(ins,0xdb5c)!=('ldi','r30, 0xec') or op(ins,0xdb5e)!=('ldi','r31, 0x07'):
            raise ValueError('unexpected requestedDuty pointer')
        for node in graph:
            pc = node[0][0]
            if pc in (0xdb5e,0xdb60,0xdb62) and {v[0][0] for v in graph.pred[node]}!={pc-2}:
                raise ValueError('alternate entry to requestedDuty store')
    return pcs, len(targets)


def inspect(g,blocked,cost,ins):
    rows, graphs = {}, {}
    for key,rules in (('wide',{}),('line',RULES),('slot',RULES | {0xe7c4:0xe7c6}),
                      ('wait',RULES | {0xe7c4:0xe7c8}),('noZStep',RULES | {0x2d26c:0x2d26e})):
        graph,slots,sites = prefix(g,blocked,cost,rules,key=='wide')
        pcs,targets = writes(graph,ins)
        if key in ('line','noZStep'):
            # Rebase at the fourth admission. Independent maxima may
            # otherwise not be subtracted to bound the remaining path.
            gate, = (v for v in graph if v[0][0]==0x2d216 and v[1]==3)
            suffix = graph.subgraph(nx.descendants(graph,gate)|{gate})
            assert nx.dag_longest_path_length(suffix,weight='clocks') == (135 if key=='line' else 105)
        graphs[key] = graph
        rows[key] = dict(addresses=len(pcs),slots=slots,directTargets=targets)
        if key=='line':
            assert rules.keys() <= pcs
            assert sites == {(0,0xe7a4):202,(1,0xe7a6):203,(2,0xe7a8):204,
                             (3,0xe7cc):222,(4,0xe7ce):223,(3,0x2d216):381,(4,0x2d2d2):516}
            assert all(u[1]==(0xe8d0,) for u,_ in graph if u[0] in (0x2d216,0x2d2d2))
            assert op(ins,0x2dc28)==('sbrs','r18, 7') and op(ins,0x2d216)[0]=='cli'
            assert [op(ins,p)[0] for p in (0x2d2cc,0x2d2ce,0x2d2d2)]==['sei','lds','lds']
    wide,active,slot,wait = (graphs[k] for k in ('wide','line','slot','wait'))
    assert rows['wide']['addresses']==486 and tuple(rows['wide']['slots'])==x_gap.WIDE
    assert rows['line']['addresses']==313 and tuple(rows['line']['slots'])==x_gap.REGULAR
    assert rows['noZStep']['slots']==[202,203,204,381,486]
    assert set(active)==set(slot)|set(wait) and set(active.edges)==set(slot.edges)|set(wait.edges)
    assert set(slot)<=set(wide) and set(slot.edges)<=set(wide.edges)
    assert {u[0] for u,_ in set(active)-set(wide)} == {0xe7c8,0xe7ca,0xe7cc,0xe7ce}
    # Without the Z or E admission condition an earlier RETI is possible
    # in the control-flow graph. Do not silently drop such a continuation.
    for missing in (0x2d278,0x2dc24,0x2dc6a):
        try:
            prefix(g,blocked,cost,{k:v for k,v in RULES.items() if k!=missing})
        except ValueError as e:
            assert str(e)=='path ends at 0xe6a2 with 4 admissions'
        else:
            raise AssertionError(f'missing countercheck {missing:#x}')
    return rows


def run(source,*archives):
    arm.current.bind(archives)
    with ZipFile(archives[0]) as z:
        symbols = z.read('RF2000-X44/symbols-by-size.txt').decode().splitlines()
        assert '08391221 00000017 B Printer::extrusionOutput' in symbols
        assert any(line.startswith('08390636 00000004 B ') and 'requestedDuty' in line for line in symbols)
    old = arm.motion
    rows = {}
    def capture(g,blocked,cost,ins,irq):
        rows.update(inspect(g,blocked,cost,ins))
        return old(g,blocked,cost,ins,irq)
    with patch.object(arm,'motion',capture):
        previous = x_work.minimums(source,*archives)
    assert previous['wide']==rows['wide']['slots'] and previous['regular']==rows['line']['slots']
    return dict(sha=arm.current.CURRENT,rows=rows,rejections=3,
                gap=x_gap.bound(rows['line']['slots']),runHistory=False,releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('parallel.d.x_stores SOURCE 3002.zip 1438.zip')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
