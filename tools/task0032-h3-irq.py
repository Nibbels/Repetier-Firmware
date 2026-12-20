#!/usr/bin/env python3
"""Independent, bounded walk of the linked IRQ graphs behind Task0032 H3.

Use the reviewed CFG, loop premises and 3-byte-PC cost table. Do not rely on
the forward path planner or its summaries. Enumerate reachable trial counts,
then solve backwards from RETI. This does not certify the loop premises or a
complete schedule. Do not modify the P0 release gate or its reference pins.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx


# On these builds the two outer direct retries enclose 14 more loop instances.
# An applied bound counts a taken feedback edge, not the initial pass.
CAPS = {('division32', 32): 35, ('division16', 15): 16, ('sqrt15', 14): 18,
        ('periodIndexShift', 2): 16, ('periodIndexShift', 4): 16,
        ('periodIndexShift', 5): 16, ('queuedExitShift5', 4): 4,
        ('scaleShift10', 9): 7, ('directRetry', 1): 2}


def cycles(graph):
    return [s for s in nx.strongly_connected_components(graph)
            if len(s)>1 or any(graph.has_edge(x,x) for x in s)]


def counters(graph, irq):
    budget = irq['conditionalOwnCpuBudget']
    assert budget['closedConditionalGraph'] and not budget['includesNestedIrqTime']
    assert not budget['releaseProof'] and budget['completedSlotBound']['maximumCompletedSlots']==1
    assert set(budget['bodyUpperCyclesByAssumedMaxGroup']) == {'1'}
    records = budget['loopComponentsAtGroup1']
    assert Counter((r['role'],r['backedgeBudget']) for r in records)==CAPS
    ledgers = Counter()
    physical = {}
    for r in records:
        a,b = int(r['from'],16),int(r['to'],16)
        n = r['backedgeBudget']
        assert n==r['appliedBackedgeBudget'] and r['cutStateEdges']==1
        assert r['componentCycles']==(n+1)*r['maxSegmentCycles']
        kind = int(r['role'] != 'directRetry')
        assert r['priority']==kind*2
        item = kind, n, r['states'], r['role']
        assert physical.setdefault((a,b),item)==item
        ledgers[(a,b),item]+=1
    original = cycles(graph)
    assert len(original)==irq['unresolvedOwnCpuCycles']==len(irq['ownCpuCyclesComponents'])==116
    assert sorted(map(len,original))==sorted(c['states'] for c in irq['ownCpuCyclesComponents'])
    assert irq['ownCpuBodyCycles'] is None
    inner, outer, limits = {}, {}, {}
    residual=graph.copy()
    for depth, components in [(0, original), (1, None)]:
        if depth:
            components = cycles(residual)
            assert len(components)==128
        for c in components:
            candidates = [(u,v) for u in c for v in residual.successors(u)
                          if v in c and (u[0],v[0]) in physical
                          and physical[u[0],v[0]][0]==depth]
            if not candidates and not depth:
                continue
            (u,v), = candidates
            k=(u[0],v[0])
            item=physical[k]
            assert item[2]==len(c) and ledgers[k,item]>0
            ledgers[k,item]-=1
            residual.remove_edge(u,v)
            limits[u,v]=item[:2]
            group = inner if depth else outer
            for x in c:
                assert x not in group
                group[x]=u
    assert not any(ledgers.values()) and len(limits)==sum(CAPS.values())
    assert nx.is_directed_acyclic_graph(residual)
    return outer, inner, limits


def solve(graph, root, ins, cost, blocked, setup):
    # A retry starts the inner arithmetic over. A return to a caller also
    # discards the old loop counter. No state can enter an inner loop from a
    # different outer context without resetting both counts.
    outer,inner,limits=setup
    def successors(key):
        x,i,j=key
        for y in graph.successors(x):
            a=i if x in outer and outer[x]==outer.get(y) else 0
            b=j if x in inner and inner[x]==inner.get(y) else 0
            if (x,y) in limits:
                kind,limit=limits[x,y]
                if not kind:
                    if a>=limit:continue
                    a+=1
                    b=0
                else:
                    if b>=limit:continue
                    b+=1
            yield y,a,b
    # Iterative depth-first postorder, with no recursion-depth assumption.
    base=(root,0,0)
    work=[(base,False)]
    active=set()
    best={}
    physical=set()
    while work:
        state,exiting=work.pop()
        if state in best:continue
        x=state[0]
        if not exiting:
            assert state not in active
            active.add(state)
            work.append((state,True))
            work.extend((n,False) for n in successors(state) if n not in best)
            continue
        active.remove(state)
        physical.add(x)
        edges=[best[n] for n in successors(state) if best[n] is not None]
        op=ins[x[0]][1]
        if not edges:
            if graph.out_degree(x):
                # The last trial cannot take another feedback edge. A
                # suffix reaching only exhausted edges is not an exit.
                best[state]=None
                continue
            assert op=='reti', (hex(x[0]),op)
            edges=[(0,0,0,0)]
        c=cost(op)
        # suffix maxima from x, blocked total, run until first opportunity,
        # and longest interval after any opportunity (including that op).
        body=c+max(e[0] for e in edges)
        masked=c*(x in blocked)+max(e[1] for e in edges)
        run=c+max(e[2] for e in edges)
        longest=max(run,max(e[3] for e in edges))
        best[state]=(body,masked,run if x in blocked else 0,longest)
    assert physical==set(graph) and not active and best[base] is not None
    body,masked,_,longest=best[base]
    return (body,masked,longest),len(best)


def verify_bound(row, expected):
    b=row['conditionalOwnCpuBudget']
    p=b['pathBudget']
    assert p['closedConditionalPaths'] and not p['releaseProof']
    v=p['byAssumedMaxGroup']['1']
    assert expected==(v['bodyUpperCycles'], v['admissionBlockedBodyUpperCycles'],
                      v['intrinsicAdmissionGapOwnUpperCycles']), (expected,tuple(v.values())[:4])
    assert expected[0]<=b['bodyUpperCyclesByAssumedMaxGroup']['1']


def events(graph, root, ins, cost, markers):
    # Exhaustive reverse transfer over the 16 subsets of the four PWM events,
    # or the two UDRE paths. Every selection must terminate at RETI.
    assert nx.is_directed_acyclic_graph(graph)
    paths={}
    for x in reversed(list(nx.topological_sort(graph))):
        code=ins[x[0]][1]
        step=cost(code)
        bit=markers.get(x[0],0)
        out={}
        if not graph.out_degree(x):
            assert code=='reti'
            out[bit]=step
        for y in graph.successors(x):
            for mask,previous in paths[y].items():
                assert not bit&mask
                out[bit|mask]=max(out.get(bit|mask,0),previous+step)
        paths[x]=out
    return paths[root]


def verify_events(graph, root, ins, cost, v, row):
    if v==26:
        udr,={x[0] for x in graph if ins[x[0]][1]=='sts' and
              ins[x[0]][2].split(';')[0].strip().lower().startswith('0x00c6,')}
        actual=events(graph,root,ins,cost,{udr:1})
        expected={'emptyRing':actual[0], 'byteDelivered':actual[1]}
        assert expected==row['txEventBodyCycles']=={'emptyRing':54,'byteDelivered':80}
    else:
        diag=row['eventCostDiagnostic']
        bits={name:1<<n for n,name in enumerate(('heaterFrame','compensation','adcPublication','keyScan'))}
        markers={int(addr,16):bits[name] for name,addr in diag['eventSites'].items()}
        assert len(markers)==len(bits)==4
        actual=events(graph,root,ins,cost,markers)
        classes=diag['pathClasses']
        assert len(classes)==16 and set(actual)==set(range(16))
        assert {sum(bits[e] for e in r['events']):r['bodyCycles'] for r in classes}==actual
    assert max(actual.values())==row['ownCpuBodyCycles']
    return actual


def rejects(check, row, change):
    damaged = deepcopy(row)
    change(damaged)
    try:
        check(damaged)
    except AssertionError:
        return
    raise AssertionError('Changed certificate accepted')


def exercise(z, root_path, board):
    sys.path.insert(0,str(root_path/'tools/task0034'))
    src=runpy.run_path(str(root_path/'tools/task0034/irq-mask-cfg.py'))
    q=json.loads(z.read('task0032/irq-cpu.json'))['boards'][board]
    a=json.loads(z.read('a73-linked.json'))['boards'][board]['interrupts']
    budget=q['17']['conditionalOwnCpuBudget']
    assert budget['elfSha256']==sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()
    for name,pin in budget['sourceSha256'].items():
        assert pin==sha256(z.read(board+'/build/sketch/'+name)).hexdigest()
    assert set(q)==set(a)=={'17','21','22','23','25','26','32'}
    for v in q:
        for k in ('ownCpuBodyCycles','unresolvedOwnCpuCycles','ownCpuCyclesComponents','states',
                  'acyclicAdmissionMaskedBodyCycles','unresolvedAdmissionMaskedCycles'):
            assert q[v][k]==a[v][k]
        assert q[v]['unresolvedAdmissionMaskedCycles']==0
        if v!='17':
            assert q[v]['ownCpuBodyCycles'] and not q[v]['unresolvedOwnCpuCycles']
    namespace=src['inventory'].__globals__
    original=namespace['admission_blocked_states']
    vectors={int(p[0],16):int(p[3].split('_')[-1])
             for p in (line.split() for line in z.read(board+'/symbols.txt').decode().splitlines())
             if len(p)==4 and p[3] in ('__vector_17','__vector_22','__vector_26')}
    passed={}
    def capture(g,ins):
        root=next(iter(g))
        blocked=original(g,ins)
        v=vectors.get(root[0])
        if v is None or v in passed:return blocked
        row=q[str(v)]
        assert len(g)==row['states'] and not g.in_degree(root)
        if v==17:
            result,count=solve(g,root,ins,src['cost'],blocked,counters(g,row))
            print(board,'T1',result,'expanded',count,flush=True)
            verify_bound(row,result)
            def loops(d):
                return d['conditionalOwnCpuBudget']['loopComponentsAtGroup1']
            for change in (lambda d: loops(d).pop(),
                           lambda d: loops(d)[0].update(appliedBackedgeBudget=0),
                           lambda d: loops(d)[0].update(componentCycles=1)):
                rejects(lambda d:counters(g,d),row,change)
            for name in ('bodyUpperCycles','admissionBlockedBodyUpperCycles',
                         'intrinsicAdmissionGapOwnUpperCycles'):
                def shorter(d):
                    d['conditionalOwnCpuBudget']['pathBudget']['byAssumedMaxGroup']['1'][name]-=1
                rejects(lambda d:verify_bound(d,result),row,shorter)
            passed[v]=result
        else:
            check=lambda d:verify_events(g,root,ins,src['cost'],v,d)
            passed[v]=check(row)
            if v==22:
                def wrong(d):
                    d['eventCostDiagnostic']['pathClasses'][0]['bodyCycles']-=1
                rejects(check,row,wrong)
                rejects(check,row,lambda d:d['eventCostDiagnostic']['pathClasses'].pop())
            else:
                for name in ('emptyRing','byteDelivered'):
                    def wrong(d):
                        d['txEventBodyCycles'][name]-=1
                    rejects(check,row,wrong)
        return blocked
    with patch.dict(namespace,admission_blocked_states=capture):
        src['inventory'](z,board,constant_pwm=True)
    assert set(passed)=={17,22,26}
    print('H3 IRQ',board,passed[17],len(passed[22]),passed[26],'controls=10 releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Python assertions required')
    source,checkout,sha,digest,*boards=sys.argv[1:]
    assert sha256(Path(source).read_bytes()).hexdigest()==digest
    with ZipFile(source) as z:
        a=json.loads(z.read('summary.json'))
        assert a['sha']==json.loads(z.read('task0032/irq-cpu.json'))['testedMerge']==sha
        assert json.loads(z.read('a73-linked.json'))['merge']==sha and not a['failures']
        for board in (boards or sorted(a['targets'])):exercise(z,Path(checkout),board)
